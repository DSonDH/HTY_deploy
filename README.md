from 23/12/15
written by Doo-Hwan Son, MinKi Chun

# 특화 해양 예보 총수위 예측 현업화 프로젝트
Total Wave Height prediction (time-series forecasting)
Do prediction using observation features (24 hours or 48 hours)
Generate SHAP values for each prediction time, and save the result to a DB and csv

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

## TODO:
  - KeyError @ khoa_buoyNtide.py tongyeong 에러가 8월 거의 대부분 나는것같았음. 왜그런건지 확인 어떻게 할 수 있을까?
  - DL shap 구현
    - shap_rain 다시 집어넣기
  - DL 학습 프로젝트에서 column이름 통일이 안되있어서 여기서 지저분하게 하드코딩한 부분이 여기저기 있음. 통일하면 더 깔끔해질듯.

(작년에 하다만거: 바다누리에서 가져오던 자료를 ocean db에서 가져와 인풋테이블 삽입하도록 수정  
(사내 ocean db에 샘플이 없어 쿼리, 소스코드 틀만 짜놓고 현업화시 에디터로 수정 필요함))
