from 23/12/15
written by Doo-Hwan Son, MinKi Chun

# 특화 해양 예보 총수위 예측 API로 실증 및 현업화 프로젝트
Total Wave Height time-series forecasting
Do forecasting using observation features (48 hours)
Generate SHAP values for each prediction time, and save the result to a DB and csv
(Step3: compare results with tide observation or all4land outputs)
(Step3-2: modify results based on real flood cases)

# 사용법
## 1: 모듈설치 (인터넷이 가능해야함!)
VSCode 등 IDLE설치  
Miniconda 설치  

git clone https://github.com/UST21RND/HTY_deploy.git
conda remove --name hty --all
conda create -n hty python=3.9
conda activate hty
pip install -r requirements.txt

 - models.zip 설치 (고용량이므로 별도로 존재)
 - db 설치(pgadmin4)
 - db table 설정
 - db primary key 설정

## 2: 실행 (인터넷이 가능해야함!)
hty_deploy 폴더로 이동  
아래 명령어 실행
```python3
conda activate hty
python src/main.py 2024081209
```

## 3: 결과 확인
save\output에 저장되는 항 별 csv파일에 관측조위, 인공지능이 예측한 조위, 천문조가 저장됨

* 실제 db에 값 저장되는지 확인하려면, pgAdmin 설치해야함 (management tools for PostgreSQL)


# project structure
1. conf 
configure for all works

2. save/log
log text files per each day will be here

3. save/meta
model outputs will be here (not final result. final result will be recored in some db)

4. models
trained models are here

5. src
all python source codes are here

# memo
 - 한 시간대 3개 지점 돌리는데 1분걸림. ML일때보다 시간 절반으로 줄어듬.
 - Step3:


## TODO 반영된 것
  - 결측을 대체해서 임시로 넣는 값을 -inf로 하는게 맞는듯. db에서 호환이 되는지는 확인해야하지만. 왜냐면 -99값은 실제로 존재하는 값이 될수도 있고, 나중에 처리과정에서 (m to cm) -99값이 -9900값으로 바뀌고, -99 filtering에서 -9900값이 안바뀔 수 있으므로.
  - DL모델 missing modal (줄여서 MM)의 성능확인해서 결측 많을때 도움이 되는지 확인: 그닥 차이가 없었음.
  - 항 이름 대문자로 일괄 바꿈
  - 위경도 좌표 config에서 code이름으로 저장함

## TODO: 
  - warning 뜨는것들 고치기 
  1. 
    D:\2024\HTY\Code\HTY_deploy\src\Step0_2_data_prepare_DL\kma_asos.py:61: ChainedAssignmentError: A value is trying to be set on a copy of a DataFrame or Series through chained assignment.
    When using the Copy-on-Write mode, such chained assignment never works to update the original DataFrame or Series, because the intermediate object on which we are setting values always behaves as a copy.
    Try using '.loc[row_indexer, col_indexer] = value' instead, to perform the assignment in a single step.

  2. 
    df_oneSt_oneTyphn.iloc[idx_start : idx_end + 1].interpolate(inplace=True)
    D:\2024\HTY\Code\HTY_deploy\src\Step0_2_data_prepare_DL\kma_typhoon.py:289: ChainedAssignmentError: A value is trying to be set on a copy of a DataFrame or Series through chained assignment using an inplace method.
    When using the Copy-on-Write mode, such inplace method never works to update the original DataFrame or Series, because the intermediate object on which we are setting values 
    always behaves as a copy.

  3.
    D:\2024\HTY\Code\HTY_deploy\src\main.py:15: UserWarning: pandas only supports SQLAlchemy connectable (engine/connection) or database string URI or sqlite3 DBAPI2 connection. 
    Other DBAPI2 objects are not tested. Please consider using SQLAlchemy.
      output = pd.read_sql(
    Backend qtagg is interactive backend. Turning interactive mode on.

  - load_from_db.py에 load_features_DL에서 db에 시간이 중복이면(db에 여러번 쌓은것) 그걸 처리하는 방법추가? 그냥 마지막꺼 선택하는게 최선인지?

  - 적합한 값의 범위인지 확인하기
    - 지금은 nan이면 임의의 값 (-99나 0)으로 넣지만, 추가로 학습자료 range와 k-std만큼 벗어나는 값을 대체하여 DL의 입력값은 컨트롤하는게 안정적인 것 같다. -99로 대체하는것도 절댓값이 너무 커버려서 output이 이상하게나오기도 하는 것 같은데. 어떤 값으로 넣는게 좋을지 고민해봐야함. . .
    - 이는 -99라는 큰 값을 norm한다고 해도 상대적으로 큰 값이고 모델의 특성상 계속 feature vector에 영향을 줘서 결과가 이상하게 나온듯 ... ? ML모델이랑은 다르게
     
  - astro time index가 DL에서 1시간씩 밀려있는거같은데 확인!
  - DL모델 결과는 안밀려있는지, 같이 1시간씩 밀려있는거 아닌지 확인!

