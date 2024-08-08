from 23/12/15
written by Doo-Hwan Son, MinKi Chun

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
  - step0는 디버깅 됬다고 함. 그 뒤 부터 결과표출까지 디버깅하기
  - 결과표출을 경로 A에 Ymd_station.csv 형식으로 저장할까 함.  
    경로A는 사용자입력으로 받도록 할까? 아님 하드코딩할까


(작년에 하다만거: 바다누리에서 가져오던 자료를 ocean db에서 가져와 인풋테이블 삽입하도록 수정  
(사내 ocean db에 샘플이 없어 쿼리, 소스코드 틀만 짜놓고 현업화시 에디터로 수정 필요함))

2. code minor improvements
  - FIXME: api호출시 에러나면 여기서 out of index 발생
  - FIXME: Windows 환경에서 module import가 안된다고 함. 왜그런지 디버깅 필요...
  - ~~data do not exist!" 안나와야될 때 나오고있는듯 함
  - db를 계속 정의하는게 맞나? argument로 동일한 개체를 넘겨주면 계속 새로 연결시도하는 오버헤드가 줄어들수도 있을 것 같음. global variable로 정의하던지?
  - load_from_DB에서 .replace 부분을 살펴보면, 수치모델있으면 대체하고, 없으면 -99로 채워넣음
  - shap_rain을 계산에서 뺐음. 올해는 다시 집어넣기
  - db에 저장할때 twh_input, twh_inputs 구분이 필요없을거같은데 ?
  - 240630, 20240630 로그가 둘 다 저장되고있음 고치기