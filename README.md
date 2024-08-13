from 23/12/15
written by Doo-Hwan Son, MinKi Chun

# 특화 해양 예보 총수위 예측 현업화 프로젝트

1. Total Wave Height prediction (time-series forecasting)
Do prediction using observation features (24 hours or 48 hours)
Generate SHAP values for each prediction time, and save the result to a DB and csv


# steps: 모듈설치 (인터넷이 가능해야함!)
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

# step2: 실행 
hty_deploy 폴더로 이동  
아래 명령어 실행
```python3
conda activate hty
python src/main.py 2024081209
```

# step3: 결과 확인
save\output에 저장되는 항 별 csv파일에 관측조위, 인공지능이 예측한 조위, 천문조가 저장됨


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
  - 1시간마다 돌아가도 문제없게 수정
  - 결과표출을 경로 A에 Ymd_station.csv 형식으로 저장할까 함.  
    경로A는 사용자입력으로 받도록 할까? 아님 하드코딩할까

(작년에 하다만거: 바다누리에서 가져오던 자료를 ocean db에서 가져와 인풋테이블 삽입하도록 수정  
(사내 ocean db에 샘플이 없어 쿼리, 소스코드 틀만 짜놓고 현업화시 에디터로 수정 필요함))

2. code minor improvements TODO lists
  - FIXME: api호출시 에러는 매우 간헐적으로 발생함. 그냥 다시 돌리는 게 구현상 편함.
  - TODO: db를 계속 정의하는게 맞나? argument로 동일한 개체를 넘겨주면 계속 새로 연결시도하는 오버헤드가 줄어들수도 있을 것 같음: 민기씨 조언으로는 아주 큰 db면 그게 좋은데 아직은 그럴필요는 없다고 함. 하지만 습관들여놓으면 좋을 것 같으니 나중에 바꿀 예정
  - load_from_DB에서 .replace 부분을 살펴보면, 수치모델있으면 대체하고, 없으면 -99로 채워넣음
  - shap_rain을 계산에서 뺐음. 올해는 다시 집어넣기
  