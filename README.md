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

2. save/log
log text files per each day will be here

3. save/meta
model outputs will be here (not final result. final result will be recored in some db)

4. models
trained models are here

5. src
all python source codes are here

## TODO
1. 바다누리에서 가져오던 자료를 ocean db에서 가져와 인풋테이블 삽입하도록 수정 (사내 ocean db에 샘플이 없어 쿼리, 소스코드 틀만 짜놓고 현업화시 에디터로 수정 필요함)

2. code minor improvements
