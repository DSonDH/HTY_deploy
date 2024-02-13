from 23/12/15
written by Doo-Hwan Son

# 특화 해양 예보 총수위 예측 현업화 프로젝트

1. sea level(Strom Wave Height) prediction (time-series forecasting)
Do prediction using observation features (24 hour with 1hour interval).
Generate SHAP values for each prediction time
save the result to a DB

# project structure
1. conf 
configure for all works

2. log
log text files per each day will be here

3. meta
model outputs will be here (not final result. final result will be recored in some db)

4. models
trained models are here

5. src
all python source codes are here

## TODO

1. step0, step1, step2 입력, 출력자료를 main에서 컨트롤하도록 코드 통합 중
  - main.py 의 command line인자로 날짜를 불러와 ?

2. 바다누리에서 가져오던 자료를 ocean db에서 가져와 인풋테이블 삽입하도록 수정 (사내 ocean db에 샘플이 없어 쿼리, 소스코드 틀만 짜놓고 현업화시 에디터로 수정 필요함)

3. docker환경 실험

4. 다양한 상황에 대한 입력자료를 샘플로 만들어서, 디버깅하기

5. 현업화
