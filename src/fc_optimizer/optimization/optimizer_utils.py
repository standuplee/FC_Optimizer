import os
import pandas as pd
import numpy as np
import numpy_financial as npf
from scipy.optimize import differential_evolution
from fc_optimizer.evaluation.FuelCellSimulator import FuelCellSimulator
from fc_optimizer.evaluation.fc_economic_analysis import FullEconomicAnalyzer

# ==========================================
# [데이터 매핑] 효율 및 시나리오 설정
# ==========================================
# 타입별/연료별 효율 매핑 (PEMFC: 0, SOFC: 1 / LNG: 0, H2: 1)
EFFICIENCY_MAP = {
    (0, 0): {'elec': 0.39, 'heat': 0.48}, # PEMFC - LNG
    (0, 1): {'elec': 0.51, 'heat': 0.48}, # PEMFC - H2
    (1, 0): {'elec': 0.53, 'heat': 0.37}, # SOFC - LNG
    (1, 1): {'elec': 0.60, 'heat': 0.30}, # SOFC - H2
}

# 연료 가격 (LNG는 기존 단가 사용, H2는 kg당 가격을 MJ로 환산 필요)
# H2: 4,176원/kg (저위발열량 LHV 약 120 MJ/kg 가정 시 약 34.8원/MJ)
FUEL_PRICE_MAP = {
    0: 82.8,  # LNG (원/MJ, VAT 별도)
    1: 34.8   # H2 (원/MJ, VAT 별도, 4176/120)
}

# 탄소배출권 가격 시나리오 (원/ton)
CO2_PRICE_SCENARIOS = [9000, 27000, 48000]

# 전기요금 상승률 시나리오
ELEC_ESC_SCENARIOS = [0.05, 0.10, 0.15]

# ==========================================
# [함수] 설계 변수를 Specs와 Params로 변환
# ==========================================
def build_specs_and_params(x):
    # x = [P_fc, type_idx, fuel_idx, esc_idx, co2_idx]
    p_fc, t_idx, f_idx, e_idx, c_idx = x[0], int(round(x[1])), int(round(x[2])), int(round(x[3])), int(round(x[4]))
    
    # 1. 기술 사양(Specs) 구축
    eff = EFFICIENCY_MAP[(t_idx, f_idx)]
    specs = {
        'P_fc': p_fc,
        'eta_e': eff['elec'],
        'eta_h': eff['heat'],
        'NG': 2.6,        # 기본 유량계수 (필요시 조정)
        'LHV': 10.55,     # MJ/Nm3
        'eta_use': 0.912,
        'T_op': 5410,     # 연간 가동시간
        'fuel_type': f_idx # 0: LNG, 1: H2
    }
    
    # 2. 경제 파라미터(Econ Params) 구축
    params = {
        'T': 30, 'r': 0.05,
        'P_elec_0': 135, 'P_heat_0': 85, 
        'P_gas_0': FUEL_PRICE_MAP[f_idx], # 연료에 따른 단가 매핑
        'e_elec': ELEC_ESC_SCENARIOS[e_idx], # 시나리오별 상승률
        'e_heat': 0.025, 'e_gas': 0.02,
        'C_unit': 3500000 if t_idx == 0 else 5000000, # PEMFC vs SOFC 단가 차등
        'a_install': 0.10, 'a_design': 0.05, 'a_etc': 0.0,
        'L_stack': 7, 'L_bop': 13,
        'C_stack_unit': 893310, 'C_bop_unit': 1611591,
        'C_consumable': 23310.92, 'C_operation': 25407.0,
        'co2_price': CO2_PRICE_SCENARIOS[c_idx]
    }
    return specs, params

# ==========================================
# [목적함수] 최적화 알고리즘이 호출할 래퍼
# ==========================================
def evaluate_design(x, bau_df):
    """최적화 목적함수 (현재 탐색 지점 출력 포함)"""
    # 1. 변수 매핑
    p_fc, t_idx, f_idx, e_idx, c_idx = x[0], int(round(x[1])), int(round(x[2])), int(round(x[3])), int(round(x[4]))
    
    # 터미널 가독성을 위한 명칭 변환
    f_type = "LNG" if f_idx == 0 else "H2"
    m_type = "PEMFC" if t_idx == 0 else "SOFC"
    
    # [로그 출력] 현재 어떤 조합을 계산 중인지 표시
    # os.getpid()를 넣으면 어떤 코어(프로세스)가 작업 중인지 알 수 있습니다.
    print(f"[PID:{os.getpid():>5}] 탐색 중 -> 용량:{p_fc:>7.1f}kW | 타입:{m_type} | 연료:{f_type} | "
          f"상승률:{ELEC_ESC_SCENARIOS[e_idx]*100:>2}% | 탄소:{CO2_PRICE_SCENARIOS[c_idx]:>6}원")
    try:
        specs, params = build_specs_and_params(x)
        
        # 1. 시뮬레이션 실행 (에너지 밸런스)
        simulator = FuelCellSimulator(specs)
        sim_results = simulator.simulate(bau_df)
        
        # 제약 조건 체크: 자립율 20% ~ 90%
        # 자립율 = (FC생산전기 합계) / (BAU전기수요 합계)
        total_gen = sim_results['FC_생산전기'].sum()
        total_demand = sim_results['전기_BAU'].sum()
        self_sufficiency = total_gen / total_demand
        
        if not (0.2 <= self_sufficiency <= 0.9):
            return 1e15  # Penalty for violating constraints
            
        # 2. 경제성 분석 실행
        # '년합계' 제외 1~12월 데이터만 전달
        monthly_sim = sim_results[sim_results['월'] != '년합계'].copy()
        monthly_sim['Month_Num'] = range(1, 13)
        
        analyzer = FullEconomicAnalyzer(monthly_sim, specs, params)
        final_df = analyzer.run_analysis()
        
        # 3. 목적함수 선택: LCC 최소화 (모든 PV의 합의 절대값)
        # LCC = 초기투자비 + 운영비PV + 교체비PV + 연료비PV - 에너지절감PV
        # 여기서는 간단히 NPV의 음수값 사용 (NPV 최대화 = -NPV 최소화)
        npv = final_df['NPV_Cumulative'].iloc[-1]
        
        print(f"  >> [계산완료] NPV: {npv:,.0f}원")
        
        return -npv # NPV를 최대화하기 위해 음수 반환
        
    except Exception as e:
        return 1e15