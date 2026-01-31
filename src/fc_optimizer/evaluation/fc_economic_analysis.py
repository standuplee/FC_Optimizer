import pandas as pd
import numpy as np
import numpy_financial as npf

# ==========================================
# 1. 시뮬레이터 (사용자 작성 FuelCellSimulator)
# ==========================================
class FuelCellSimulator:
    def __init__(self, specs):
        self.specs = specs
        self.scale = specs['P_fc'] / 10
        self.unit_gas_input = specs['NG'] * specs['LHV']
        
    def load_bau_data(self, file_path, lookup_key='있음가'):
        # 실제 환경에서는 파일 경로를 사용하세요. 여기서는 구조만 유지합니다.
        df = pd.read_excel(file_path) 
        return df

    def simulate(self, bau_df, weight_type='elec_demand'):
        """연료전지 설치 후 에너지 밸런스 시뮬레이션"""
        annual_gas_fc = self.unit_gas_input * self.scale * self.specs['T_op']
        res_df = bau_df.copy()
        
        if weight_type == 'elec_demand':
            elec_weight = res_df['전기_BAU'] / res_df['전기_BAU'].sum()
            res_df['FC_가스투입'] = annual_gas_fc * elec_weight
        else:
            res_df['FC_가스투입'] = annual_gas_fc / 12
            
        res_df['FC_생산전기'] = res_df['FC_가스투입'] * self.specs['eta_e']
        res_df['FC_생산열'] = res_df['FC_가스투입'] * self.specs['eta_h'] * self.specs['eta_use']
        
        res_df['잔여전기(Grid)'] = (res_df['전기_BAU'] - res_df['FC_생산전기']).clip(lower=0)
        res_df['잔여난방(Grid)'] = (res_df['지역난방_BAU'] - res_df['FC_생산열']).clip(lower=0)
        res_df['총가스소비'] = res_df['가스_BAU'] + res_df['FC_가스투입']
        
        # '월' 컬럼이 숫자형태가 아닐 경우를 대비해 순서 정보 생성
        res_df['Month_Num'] = range(1, 13)
        return res_df

# ==========================================
# 2. 요금 계산 공통 함수 (엑셀 수식 반영)
# ==========================================
def calculate_monthly_energy_cost(month, elec_kwh, heat_mj, gas_mj, fc_lng_mj, is_fc_installed=False):
    ELEC_CONTRACT_KW = 20123.03
    HEAT_CONTRACT_KW = 8048.96
    
    elec_unit_map = {1:196.3, 2:196.3, 3:138.9, 4:138.9, 5:138.9, 6:220.7, 7:220.7, 8:220.7, 9:138.9, 10:138.9, 11:196.3, 12:196.3}
    gas_unit_map = {1:70.34, 2:70.34, 3:70.34, 4:69.55, 5:69.55, 6:69.48, 7:69.48, 8:69.48, 9:69.48, 10:69.55, 11:69.55, 12:70.34}

    # 전기 (부가세+기금 13.7%)
    total_elec = (ELEC_CONTRACT_KW * 7220 + elec_kwh * elec_unit_map[month]) * 1.137
    # 난방 (부가세 10%)
    total_heat = (HEAT_CONTRACT_KW * 396.79 + heat_mj * 135.71) * 1.10
    # 일반가스 (부가세 10%)
    total_gas = (1000 + gas_mj * gas_unit_map[month]) * 1.10
    # FC LNG (부가세 10%)
    total_fc_lng = (1000 + fc_lng_mj * 82.8) * 1.10 if is_fc_installed else 0

    return {'sum': total_elec + total_heat + total_gas + total_fc_lng}

# ==========================================
# 3. 경제성 분석 엔진 (Simulator 결과 수용)
# ==========================================
class FullEconomicAnalyzer:
    def __init__(self, sim_results, specs, params):
        self.sim = sim_results # '년합계'가 제외된 12개월 데이터
        self.specs = specs
        self.p = params
        self.p_fc = specs['P_fc']

    def run_analysis(self):
        # 투자비 계산
        base = self.p_fc * self.p['C_unit']
        waste = base * self.p['a_design']
        install = base * self.p['a_install']
        vat = (base + waste + install) * 0.10
        c_0 = base + waste + install + vat

        rows = []
        for n in range(self.p['T'] + 1):
            if n == 0:
                rows.append({
                    'Year': 0, 'FuelCell시스템': base, '폐열회수장치비용': waste, '설치비용': install, 'VAT': vat,
                    '스택 연료처리': 0, '그외BOP': 0, '연간소모품교체비용': 0, '연간운영/관리비용': 0,
                    '연간 에너지비용 손익예상액': 0, 'Net_Cash_Flow': -c_0
                })
                continue

            annual_bau, annual_fc = 0, 0
            esc = (1 + self.p['e_elec'])**(n-1)

            for _, m_row in self.sim.iterrows():
                m = int(m_row['Month_Num'])
                # BAU: 시뮬레이터의 BAU 컬럼 참조
                bau = calculate_monthly_energy_cost(m, m_row['전기_BAU'], m_row['지역난방_BAU'], m_row['가스_BAU'], 0, False)
                # FC: 시뮬레이터의 잔여/투입 컬럼 참조
                fc = calculate_monthly_energy_cost(m, m_row['잔여전기(Grid)'], m_row['잔여난방(Grid)'], m_row['가스_BAU'], m_row['FC_가스투입'], True)
                
                annual_bau += bau['sum'] * esc
                annual_fc += fc['sum'] * esc

            saving = annual_bau - annual_fc
            cons = self.p['C_consumable'] * self.p_fc
            oper = self.p['C_operation'] * self.p_fc
            
            s_rep, b_rep = 0, 0
            if 0 < n < self.p['T']:
                if n % self.p['L_stack'] == 0: s_rep = self.p['C_stack_unit'] * self.p_fc
                if n % self.p['L_bop'] == 0: b_rep = self.p['C_bop_unit'] * self.p_fc

            net_cf = saving - (cons + oper) - (s_rep + b_rep)
            rows.append({
                'Year': n, 'FuelCell시스템': 0, '폐열회수장치비용': 0, '설치비용': 0, 'VAT': 0,
                '스택 연료처리': s_rep, '그외BOP': b_rep, '연간소모품교체비용': cons, '연간운영/관리비용': oper,
                '연간 에너지비용 손익예상액': saving, 'Net_Cash_Flow': net_cf
            })

        df = pd.DataFrame(rows)
        df['PV'] = df['Net_Cash_Flow'] / ((1 + self.p['r'])**df['Year'])
        df['NPV_Cumulative'] = df['PV'].cumsum()
        return df

# ==========================================
# 4. 실행 및 리포트 저장
# ==========================================
def export_final_report(df, filename="Fuel_Cell_LCC_Analysis.csv"):
    rows = [
        ('CAPEX', None),
        ('FuelCell시스템', df['FuelCell시스템']),
        ('폐열회수장치비용', df['폐열회수장치비용']),
        ('설치비용', df['설치비용']),
        ('VAT', df['VAT']),
        ('Replacement Cost', None),
        ('스택 연료처리', df['스택 연료처리']),
        ('그외BOP', df['그외BOP']),
        ('CAPEX 합계', df[['FuelCell시스템','폐열회수장치비용','설치비용','VAT','스택 연료처리','그외BOP']].sum(axis=1)),
        ('OPEX', None),
        ('연간소모품교체비용', df['연간소모품교체비용']),
        ('연간운영/관리비용', df['연간운영/관리비용']),
        ('OPEX 합계', df['연간소모품교체비용'] + df['연간운영/관리비용']),
        ('연간 총비용', df[['FuelCell시스템','폐열회수장치비용','설치비용','VAT','스택 연료처리','그외BOP','연간소모품교체비용','연간운영/관리비용']].sum(axis=1)),
        ('Annual Savings', None),
        ('연간 에너지비용 손익예상액', df['연간 에너지비용 손익예상액']),
        ('누적 NPV', df['NPV_Cumulative'])
    ]
    final_data = []
    labels = []
    for label, series in rows:
        labels.append(label)
        final_data.append(series.values if series is not None else [None]*len(df))
    
    out_df = pd.DataFrame(final_data, index=labels, columns=df['Year'])
    out_df.to_csv(filename, encoding='utf-8-sig')
    return out_df

# 메인 실행부
if __name__ == "__main__":
    # 1. 기술 사양 및 경제 파라미터 설정
    SPECS = {
        'P_fc': 4540, 'eta_e': 0.485, 'eta_h': 0.23, 'NG': 2.6, 
        'LHV': 10.55, 'eta_use': 0.912, 'T_op': 5410
    }
    ECON_PARAMS = {
        'T': 30, 'r': 0.05, 'P_elec_0': 135, 'P_heat_0': 85, 'P_gas_0': 65,
        'e_elec': 0.03, 'e_heat': 0.025, 'e_gas': 0.02, 'C_unit': 3500000, 
        'a_install': 0.10, 'a_design': 0.05, 'a_etc': 0.0, 'L_stack': 7, 'L_bop': 13,
        'C_stack_unit': 893310, 'C_bop_unit': 1611591, 'C_consumable': 23310.92, 'C_operation': 25407.0
    }

    # 2. 시뮬레이터 초기화
    simulator = FuelCellSimulator(SPECS)
    
    # 3. 데이터 로드 (이 부분이 누락되었거나 변수명이 달랐을 것입니다)
    # 실제 파일 경로에 맞게 수정하세요 (예: 'energy_used_selected.csv')
    file_path = 'energy_used_selected.xlsx'
    
    # simulator 클래스 내부의 load_bau_data 함수를 통해 bau_df를 생성합니다.
    # 만약 load_bau_data가 bau_df를 반환하도록 설계했다면:
    bau_df = simulator.load_bau_data(file_path, lookup_key='있음가') 

    # 4. 시뮬레이션 가동
    sim_results = simulator.simulate(bau_df) 
    
    # 5. 경제성 분석기 가동
    # '년합계' 행이 포함되어 있다면 제외하고 전달
    monthly_sim = sim_results[sim_results['월'] != '년합계'].copy()
    analyzer = FullEconomicAnalyzer(monthly_sim, SPECS, ECON_PARAMS)
    df_res = analyzer.run_analysis()
    
    # 6. 리포트 저장
    export_final_report(df_res, filename="Fuel_Cell_LCC_Final.csv")