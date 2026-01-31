import pandas as pd
import numpy as np

class FuelCellSimulator:
    def __init__(self, specs):
        """
        연료전지 사양을 초기화합니다.
        :param specs: P_fc, eta_e, eta_h, NG, LHV, eta_use, T_op를 포함한 딕셔너리
        """
        self.specs = specs
        self.scale = specs['P_fc'] / 10
        self.unit_gas_input = specs['NG'] * specs['LHV']
        
    def load_bau_data(self, file_path, lookup_key='있음가'):
        """
        엑셀 또는 CSV 파일에서 BAU 데이터를 로드합니다.
        """
        # 파일 확장자에 따라 읽기 방식 결정
        if file_path.endswith('.csv'):
            try:
                df = pd.read_csv(file_path, header=None, encoding='cp949')
            except:
                df = pd.read_csv(file_path, header=None, encoding='utf-8')
        else:
            df = pd.read_excel(file_path, header=None)

        indices = df[df.iloc[:, 3] == lookup_key].index.tolist()
        
        # 실제 데이터 행 매핑 (전기: 1번, 가스: 3번, 지역난방: 5번 인덱스)
        # 파일 구조가 달라질 경우 이 부분을 수정하거나 파라미터로 받게 할 수 있습니다.
        elec_idx = indices[1]
        gas_idx = indices[3]
        heat_idx = indices[5]
        
        month_cols = list(range(4, 16))
        
        self.bau_df = pd.DataFrame({
            "월": [f"{i}월" for i in range(1, 13)],
            "전기_BAU": pd.to_numeric(df.iloc[elec_idx, month_cols]).values,
            "가스_BAU": pd.to_numeric(df.iloc[gas_idx, month_cols]).values,
            "지역난방_BAU": pd.to_numeric(df.iloc[heat_idx, month_cols]).values
        })
        return self.bau_df

    def simulate(self, weight_type='elec_demand'):
        """
        연료전지 설치 후 시뮬레이션을 수행합니다.
        """
        if not hasattr(self, 'bau_df'):
            raise ValueError("먼저 load_bau_data를 실행하여 데이터를 로드하세요.")

        # 연간 총 가스 투입량
        annual_gas_fc = self.unit_gas_input * self.scale * self.specs['T_op']
        
        res_df = self.bau_df.copy()
        
        # 가동량 배분 (기본값: 전기 사용량 비중 반영)
        if weight_type == 'elec_demand':
            elec_weight = res_df['전기_BAU'] / res_df['전기_BAU'].sum()
            res_df['FC_가스투입'] = annual_gas_fc * elec_weight
        else: # 균등 배분
            res_df['FC_가스투입'] = annual_gas_fc / 12
            
        # 에너지 생산량 계산
        res_df['FC_생산전기'] = res_df['FC_가스투입'] * self.specs['eta_e']
        res_df['FC_생산열'] = res_df['FC_가스투입'] * self.specs['eta_h'] * self.specs['eta_use']
        
        # 도입 후 잔여 수요 (Clip 0)
        res_df['잔여전기(Grid)'] = (res_df['전기_BAU'] - res_df['FC_생산전기']).clip(lower=0)
        res_df['잔여난방(Grid)'] = (res_df['지역난방_BAU'] - res_df['FC_생산열']).clip(lower=0)
        res_df['총가스소비'] = res_df['가스_BAU'] + res_df['FC_가스투입']
        
        # 폐열량 계산
        res_df['미사용폐열'] = (res_df['FC_생산열'] - res_df['지역난방_BAU']).clip(lower=0)
        
        # 년합계 행 추가
        summary_cols = ['전기_BAU', '가스_BAU', '지역난방_BAU', 'FC_가스투입', 
                        'FC_생산전기', 'FC_생산열', '잔여전기(Grid)', '잔여난방(Grid)', '총가스소비', '미사용폐열']
        total_row = res_df[summary_cols].sum()
        total_row['월'] = '년합계'
        
        self.results = pd.concat([res_df, pd.DataFrame([total_row])], ignore_index=True)
        return self.results

    def get_annual_summary(self):
        """연간 합계 데이터만 추출하여 딕셔너리로 반환 (LCC 분석용)"""
        if not hasattr(self, 'results'):
            self.simulate()
        summary = self.results[self.results['월'] == '년합계'].iloc[0]
        return summary.to_dict()