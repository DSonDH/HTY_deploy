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

## TODO:
  - DL 현업화 구현
    - api로 데이터 불러오기
    - 하드코딩된거 최대한 줄이기
    - !!!!민기씨한테 코드리뷰 받기
    - DL 전처리방식결정 (3차원 입력자료를 만들어야 함. dataloader를 궂이 만들필요는 없어보임)
      - 항 별로 들어가는 자료의 종류가 다르므로 이를 처리하는 방안 고안해야함
      - 항 별로 각각 처리하면 코드 매우 길어질거같은데 ... string으로 입력자료 종류를 넣어주면 그것 대로 DB query가 실행되도록 꾸밀 수 있을까?
    - DL모델 작동되는지 확인
    - 결과 db에 저장 잘 되는지 확인
    - DL shap 구현
      - shap_rain 다시 집어넣기

  - TODO: db를 계속 정의하는게 맞나? argument로 동일한 개체를 넘겨주면 계속 새로 연결시도하는 오버헤드가 줄어들수도 있을 것 같음: 민기씨 조언으로는 아주 큰 db면 그게 좋은데 아직은 그럴필요는 없다고 함. 하지만 습관들여놓으면 좋을 것 같으니 나중에 바꿀 예정
  - load_from_DB에서 .replace 부분을 살펴보면, 수치모델있으면 대체하고, 없으면 -99로 채워넣음
    
(작년에 하다만거: 바다누리에서 가져오던 자료를 ocean db에서 가져와 인풋테이블 삽입하도록 수정  
(사내 ocean db에 샘플이 없어 쿼리, 소스코드 틀만 짜놓고 현업화시 에디터로 수정 필요함))

2. code minor improvements TODO lists
  - FIXME: api호출시 에러는 매우 간헐적으로 발생함. 그냥 다시 돌리는 게 구현상 편하지만 현업화할때는 어떻게 관리할까? while (count < 5) 처럼? 