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

exception safe programming ?

예외처리 얼마나 할지 상사와 논의필요
