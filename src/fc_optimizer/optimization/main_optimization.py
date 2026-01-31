import pandas as pd
from scipy.optimize import differential_evolution
# 별도 파일에서 evaluate_design 임포트
from optimizer_utils import evaluate_design, build_specs_and_params


def get_bau_analysis(file_path, lookup_key='있음가'):
    # 1. 데이터 로드 (헤더 없이 읽어서 인덱스로 접근)
    df = pd.read_excel(file_path, header=None)
    
    # 2. 특정 시나리오('있음가')가 위치한 행 인덱스 모두 찾기
    # 엑셀 구조상: 요약(0), 전기(1), 가스(2), 지역난방(3) 순서로 나타남
    indices = df[df.iloc[:, 3] == lookup_key].index.tolist()
    
    if len(indices) < 4:
        raise ValueError(f"시나리오 '{lookup_key}'에 해당하는 데이터 섹션이 부족합니다.")
        
    elec_idx, gas_idx, heat_idx = indices[1], indices[2], indices[3]
    
    # 3. 데이터 추출 (Column 4~15: 1월~12월, Column 16: 합계)
    month_cols = list(range(4, 16))
    total_col = 16
    
    months = [f"{i}월" for i in range(1, 13)]
    
    # 에너지원별 데이터 시리즈 생성
    elec_vals = df.iloc[elec_idx, month_cols].astype(float).values
    gas_vals = df.iloc[gas_idx, month_cols].astype(float).values
    heat_vals = df.iloc[heat_idx, month_cols].astype(float).values
    
    # 4. 결과 데이터프레임 구성
    bau_df = pd.DataFrame({
        "월": months,
        "전기 kWh": elec_vals,
        "가스 kWh": gas_vals,
        "지역난방 kWh": heat_vals
    })
    
    # 연합계 행 추가
    totals = pd.Series({
        "월": "년합계(BAU)",
        "전기 kWh": df.iloc[elec_idx, total_col],
        "가스 kWh": df.iloc[gas_idx, total_col],
        "지역난방 kWh": df.iloc[heat_idx, total_col]
    })
    bau_df = pd.concat([bau_df, totals.to_frame().T], ignore_index=True)
    
    # 5. 비중 및 합계 계산
    # 월별 합계
    bau_df["월별에너지수요합계"] = bau_df["전기 kWh"] + bau_df["가스 kWh"] + bau_df["지역난방 kWh"]
    
    # 각 에너지원별 비중(%) 계산
    total_elec = bau_df.iloc[-1]["전기 kWh"]
    total_gas = bau_df.iloc[-1]["가스 kWh"] if bau_df.iloc[-1]["가스 kWh"] > 0 else 1 # 0나누기 방지
    total_heat = bau_df.iloc[-1]["지역난방 kWh"]
    total_sum = bau_df.iloc[-1]["월별에너지수요합계"]
    
    bau_df["전기비중(%)"] = (bau_df["전기 kWh"] / total_elec * 100).astype(float)
    bau_df["가스비중(%)"] = (bau_df["가스 kWh"] / total_gas * 100).astype(float)
    bau_df["지역난방비중(%)"] = (bau_df["지역난방 kWh"] / total_heat * 100).astype(float)
    bau_df["합계비중(%)"] = (bau_df["월별에너지수요합계"] / total_sum * 100).astype(float)
    
    return bau_df

if __name__ == "__main__":
    # 1. 데이터 로드 (함수는 본인 파일에 정의된 것 사용)
    bau_df = get_bau_analysis('data/raw/energy_used_selected.xlsx')
    
    # 2. 최적화 범위 설정
    bounds = [
        (0.2 * 4540, 0.9 * 4540),  # P_fc
        (0, 1),                    # type_idx
        (0, 1),                    # fuel_idx
        (0, 2),                    # esc_idx
        (0, 2)                     # co2_idx
    ]
    
    # 3. 최적화 실행 (병렬 처리 지원)
    print("멀티프로세싱 최적화 탐색을 시작합니다...")
    result = differential_evolution(
        evaluate_design,
        bounds=bounds,
        args=(bau_df,),
        workers=-1,  # 이제 오류 없이 작동합니다
        maxiter=30,
        popsize=10
    )
    
    # 4. 결과 출력
    opt_specs, opt_params = build_specs_and_params(result.x)
    print("\n" + "="*30)
    print(f"최적 용량: {result.x[0]:,.2f} kW")
    print(f"최적 타입: {'PEMFC' if round(result.x[1])==0 else 'SOFC'}")
    print(f"최적 연료: {'LNG' if round(result.x[2])==0 else 'H2'}")
    print(f"최종 NPV: {-result.fun:,.0f} 원")
    print("="*30)