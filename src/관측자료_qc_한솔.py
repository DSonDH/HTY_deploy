import os
import re
from pathlib import Path
from time import sleep

import matplotlib as mpl
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
from matplotlib import font_manager
from matplotlib import font_manager as fm
from matplotlib import rc
from matplotlib.dates import date2num, num2date
from matplotlib.widgets import (
    Button,
    CheckButtons,
    RadioButtons,
    RectangleSelector,
    Slider,
)

font_name = font_manager.FontProperties(fname="c:/Windows/Fonts/malgun.ttf").get_name()
rc("font", family=font_name)  # plot내 한글 깨지는 문제 해결
mpl.rcParams["axes.unicode_minus"] = False  # 마이너스 부호 깨지는 문제 해결

TYPHOON_TIMES = {  # 상륙 전후 3일로 보는게 좋음
    "KHANUN": ["20230809", "20230811"],
    "HINNAMNOR": ["20220903", "20220907"],
    "OMAIS": ["20210821", "20210825"],
    "HAISHEN": ["20200905", "20200908"],
    "MAYSAK": ["20200901", "20200904"],
    "BAVI": ["20200825", "20200828"],
    "MITAG": ["20190929", "20191004"],
    "TAPAH": ["20190921", "20190924"],
    "LINGLING": ["20190904", "20190909"],
    "DANAS2": ["20190716", "20190720"],
    "KONG-REY": ["20180928", "20181008"],
    "SOULIK": ["20180815", "20180826"],
    "CHABA": ["20160927", "20161007"],
    "CHAN-HOM": ["20150629", "20150714"],
    "NAKRI": ["20140729", "20140804"],
    "DANAS1": ["20131003", "20131010"],
}


class QC:
    # def __init__(self, df: pd.DataFrame, params: list, stations: list, year: list):
    def __init__(self, df: pd.DataFrame, params: list, stations: list, year: list):
        self.df = df.copy(deep=True)
        self.params = params
        self.stations = stations
        self.year = year
        self.df["numdate"] = date2num(self.df["시간"])

        self.fig, self.ax = plt.subplots(figsize=(16, 8))
        self.fig.subplots_adjust(left=0.2, bottom=0.2)

        # Correct usage of rectprops
        # self.rs = RectangleSelector(self.ax, self.onselect, rectprops='box', useblit=True, button=[1], interactive=True)
        self.rs = RectangleSelector(
            self.ax,
            self.onselect,
            useblit=True,
            button=[1],
            interactive=True,
            props=dict(facecolor="red", edgecolor="black", alpha=0.5, fill=True),
        )

        self.rax = plt.axes([0.0, 0.2, 0.1, 0.3], facecolor="Grey")
        self.rax2 = plt.axes([0.0, 0.5, 0.1, 0.3], facecolor="Grey")

        self.rb_param = RadioButtons(self.rax, tuple(self.params), active=0)
        self.rb_station = RadioButtons(self.rax2, tuple(self.stations), active=0)
        self.rb_param.on_clicked(self.update_axes)
        self.rb_station.on_clicked(self.update_axes)
        self.update_axes()

    def dump(self):
        return self.df

    def update_axes(self, redraw_ax=True, **kwargs):
        self.param = self.rb_param.value_selected
        self.station = self.rb_station.value_selected

        row_selection_mask = self.df["stations"] == self.station
        self.xdata = self.df.loc[row_selection_mask, "numdate"]
        self.ydata = self.df.loc[row_selection_mask, self.param]

        start_date = pd.to_datetime(f"{self.year[0]}-01-01") - pd.Timedelta(weeks=1)
        end_date = pd.to_datetime(f"{self.year[1]}-12-31") + pd.Timedelta(weeks=1)

        if redraw_ax:
            self.ax.clear()
            self.ax.set_xlim(date2num(start_date), date2num(end_date))
            (self.line,) = self.ax.plot(
                self.xdata,
                self.ydata,
                marker=".",
                markerfacecolor="darkgreen",
                markeredgecolor="darkgreen",
                markersize=5,
                markeredgewidth=0.2,
                linewidth=0.5,
                color="r",
            )
            self.ax.xaxis.set_major_formatter(
                mticker.FuncFormatter(
                    lambda x, pos: num2date(x).strftime("%Y\n%m/%d\n%H:%M")
                )
            )
            self.ax.grid(True, axis="y", color="grey", alpha=0.4, linestyle="--")

            buffer = self.ydata.std()
            if self.ydata.notna().sum() > 1:
                self.ax.set_ylim(self.ydata.min() - buffer, self.ydata.max() + buffer)

            for typhoon, dates in TYPHOON_TIMES.items():
                typhoon_start = pd.to_datetime(dates[0])
                typhoon_end = pd.to_datetime(dates[1])
                self.ax.axvspan(
                    date2num(typhoon_start),
                    date2num(typhoon_end),
                    color="grey",
                    alpha=0.3,
                )
            # y축의 tick 간격 조절
            # self.ax.yaxis.set_major_locator(MaxNLocator(nbins=10))
        else:
            # 현재 축 범위 저장
            xlim = self.ax.get_xlim()
            ylim = self.ax.get_ylim()

            self.line.set_data(self.xdata, self.ydata)

            # 저장된 축 범위로 재설정
            self.ax.set_xlim(xlim)
            self.ax.set_ylim(ylim)

        self.fig.canvas.draw_idle()
        plt.show()

    def onselect(self, eclick, erelease):
        param = self.param
        station = self.station

        x1, y1 = eclick.xdata, eclick.ydata
        x2, y2 = erelease.xdata, erelease.ydata

        x_mask = np.logical_and(self.df["numdate"] > x1, self.df["numdate"] < x2)

        y_mask = np.logical_and(self.df[param] > y1, self.df[param] < y2)

        mask = (self.df["stations"] == station) & x_mask & y_mask
        self.df.loc[mask, param] = np.nan
        self.update_axes(redraw_ax=False)


# %% QC 파일 세팅

# 변수 세팅
column_name = "시간"  # 파일의 시간 컬럼명
station_name = "울릉도북서"  # FIXME: 파일명에 있는 관측소이름
year = [2013, 2023]  # 분석 시간 범위


# 파일 경로 설정
file_path = r"\\192.168.121.103\Public\1.사업관리\2024년\2024년_KHOA_해양예측정보 종합분석 및 특화 해양예보\05.데이터\QC대상\qc전\조사원\해양관측부이"

# csv 파일 리스트화
csv_files = [f for f in os.listdir(file_path) if f.endswith(".csv")]

# 파일 개수 출력
print(f"대상 폴더 내 총 파일 개수: {len(csv_files)}")

sleep(1)

# 'station_name'이 포함된 파일명 찾기
matching_files = [f for f in csv_files if station_name in f]
if not matching_files:
    raise FileNotFoundError(f"'{station_name}'가 포함된 파일을 찾을 수 없습니다.")

assert len(matching_files) == 1, f"'{station_name}'가 포함된 파일이 여러개 존재합니다."

file_name = matching_files[0]
full_file_path = os.path.join(file_path, file_name)

# 파일 읽기
df = pd.read_csv(full_file_path, encoding="cp949")
print(f"{full_file_path} 작업 시작")

# 컬럼 기본 설정  # FIXME: columns
col_basic = [
    "시간", "기압", "풍속", "풍향", "유속", "유향", "유의파고", "유의파주기", "파향"
]  # 조위관측소

# col_basic = ["지점코드", "시간", "수위", "유량"]  # 홍수통제소
# col_basic = [
#     "지점코드",
#     "시간",
#     "강수량",
#     "풍속",
#     "풍향",
#     "기압",
#     "일사",
# ]  # ASOS
# col_basic = ['시간','풍속','풍향','기압', '유의파고', '조위']
# col_basic = ['시간','수위','유량','유량_누적','유입량',',저수량','공용량','총 방류량','유입량_누적','총 방류량_누적']
# col_basic = [
#     "유향",
#     "유속",
#     "유의파고",
#     "유의파주기",
#     "파향",
#     "최대파고",
#     "최대파주기",
#     "염분",
#     "수온",
#     "풍속",
#     "풍향",
#     "최대풍속",
#     "기온",
#     "습도",
#     "기압",
#     "강수량",
#     "조위",
#     "예측조위",
# ]

# 정규 표현식을 사용하여 필요한 부분 추출  # FIXME: extract logic
pattern = r"\[(?P<agency>.*?)\]\s(?P<st_kr>.*?)_(?P<st_type>.*?)\((?P<st_code>.*?)\)_통합_(?P<year_start>\d{4})_(?P<year_end>\d{4})\.csv"
match = re.match(pattern, file_name)

if match:
    agency = match.group("agency")
    st_kr = match.group("st_kr")
    st_code = match.group("st_code")
    st_type = match.group("st_type")
    year_start = match.group("year_start")
    year_end = match.group("year_end")
else:
    raise ValueError("파일 이름에서 필요한 정보를 추출하지 못했습니다.")

# 데이터 프레임 처리
df["stations"] = st_kr
df = df.dropna(axis=1, how="all")  # 모든 열의 값이 NaN인 열 삭제
df[column_name] = pd.to_datetime(
    df[column_name], errors="coerce"
)  # 시간 열을 datetime으로 변환

if "홍수통제소" in file_name:
    df.replace(" ", np.nan, inplace=True)
    df["수위"] = pd.to_numeric(df["수위"], errors="coerce")
    df["유량"] = pd.to_numeric(df["유량"], errors="coerce")

# %%
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.dates import date2num, num2date
from matplotlib.widgets import RadioButtons, RectangleSelector

# 2. 수동 qc (2차 QC)
# %matplotlib auto  # IPython console에서 plot figure를 별도 창으로 표시하기위함

plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False
# font = ImageFont.truetype(r'C:\Windows\Fonts\malgun.ttf', 30)

# 사용 예시
params = [col for col in df.columns if col in col_basic]
# params = [col for col in df.columns]
not_params = [col for col in df.columns if col not in col_basic]
stations = [st_kr]
self = QC(df, params, stations, year)


# %% 백업 저장
import uuid

df_out = self.dump()
backup_path = rf"\\192.168.121.103\Public\1.사업관리\2024년\2024년_KHOA_해양예측정보 종합분석 및 특화 해양예보\05.데이터\QC대상\qc후\{agency}\backup"
dest = Path(os.path.join(backup_path, file_name))
os.makedirs(backup_path, exist_ok=True)

backup_dest = dest.with_name(f"{dest.stem}_{str(uuid.uuid4())}{dest.suffix}")

df_out.to_csv(backup_dest, index=False, encoding="cp949")
# shutil.copy2(dest, backup_dest)


# %% 최종파일 저장

export_col = params + not_params
export_col.remove("stations")
save_path = rf"\\192.168.121.103\Public\1.사업관리\2024년\2024년_KHOA_해양예측정보 종합분석 및 특화 해양예보\05.데이터\QC대상\qc후\{agency}"
os.makedirs(save_path, exist_ok=True)

dest = Path(os.path.join(save_path, file_name))
df_out[export_col].to_csv(dest, index=False, encoding="cp949")
