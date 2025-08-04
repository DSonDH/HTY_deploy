import requests
import sqlalchemy
import pandas as pd
import numpy as np

# from utils import logger
from omegaconf import OmegaConf
from utils import upsert_dataframe_to_db


def generate_csv_hrfco_river_DL(
    cfg: OmegaConf, dbConnection: sqlalchemy.engine.base.Connection
):
    """
    1시간 간격 정보제공
    # https://youngwonhan-family.tistory.com/entry/%EC%A0%84%EC%9E%90%EA%B3%B5%EC%8B%9C-Open-API-%ED%99%9C%EC%9A%A96-pandas-%EA%B8%B0%EC%B4%88-%EC%9E%AC%EB%AC%B4%EC%A0%9C%ED%91%9C-json-%EB%8D%B0%EC%9D%B4%ED%84%B0%EB%A5%BC-pandas-DataFrame%EC%9C%BC%EB%A1%9C-%EB%B3%80%ED%99%98
    # https://www.hrfco.go.kr/web/openapiPage/openApi.do

    수문현황정보_댐정보\수위편(2021)\4장_수위편\4.2_수위관측소일람표\4.2.1.수위일람표_환경부(2021).xls,
    4.2.2.수위관측소 일람표_한국수자원공사(2021)_수정.xls에서 강 ID확인 가능
    """
    err_log = []
    river_codes = []
    for station in cfg.data_resources.keys():
        if station in cfg.stations:
            river_codes.extend(cfg.data_resources[station]["river"])
    river_codes = list(set(river_codes))

    start_date = cfg.dates_lagging[-1]
    end_date = cfg.str_date_ymdhm
    service_key = cfg.service_keys["river"][0]

    indices_mustHave = pd.date_range(
        start=pd.to_datetime(start_date, format="%Y%m%d%H%M"),
        end=pd.to_datetime(end_date, format="%Y%m%d%H%M"),
        freq=cfg.granularity,
    )

    for river_code in river_codes:
        #FIXME: waterlevel이 아니라, dam자료를 받아야함
        url = f"https://api.hrfco.go.kr/{service_key}/waterlevel/list/1H/{river_code}/{start_date}/{end_date}.JSON"
        try:
            response = requests.get(url, verify=False, timeout=10)
            data_json = response.json()
            content = data_json["content"]
            df = pd.DataFrame(content)
            df.columns = cfg.river_columns
            df = df[["시간", "수위"]]
            df["시간"] = pd.to_datetime(df["시간"], format="%Y%m%d%H")
            df.rename(columns={"시간": "timestamp"}, inplace=True)
            df.rename(columns={"수위": "river"}, inplace=True)
            df.set_index("timestamp", inplace=True)
            df.sort_index(inplace=True)
            df = df.resample(rule=cfg.granularity).last()

            if (df["river"] == " ").any():
                print(f"hrfco_river.py {river_code} 데이터 일부 결측")
                df["river"].replace(" ", -np.inf, inplace=True)

            df["river"] = df["river"].astype("float")
            # df["river"] = df["river"].interpolate()  # -np.inf로 채우고나서 보간하는게 이상함
        except:
            print(f"Error @ hrfco_river.py_{river_code}")
            # logger(log_date,f'hrfco_river.py_{date} 데이터 전체 결측')
            indices = pd.date_range(
                start=pd.to_datetime(start_date, format="%Y%m%d%H%M"),
                end=pd.to_datetime(end_date, format="%Y%m%d%H%M"),
                freq=cfg.granularity,
            )
            df = pd.DataFrame(index=indices)
            df["river"] = -np.inf

        # 예외처리: 비어서 들어오는시간 -np.inf로 채우기
        for idx in indices_mustHave:
            if idx not in df.index:
                print("There was hidden missing time @ hrfco_river.py river")
                df.loc[idx] = -np.inf

        df.sort_index(inplace=True)  # 추가했으니 다시 정렬

        df = df.reset_index().rename(columns={"index": "timestamp"})
        df.rename(columns={"river": "value"}, inplace=True)
        df["source"] = "hrfco_river"
        df["item_code"] = "hrfco_river"
        df["obs_post_id"] = river_code

        upsert_dataframe_to_db(df, "twh_input", dbConnection)

        # record nan ratio for debugging
        inf_ratio = (df["value"] == -np.inf).sum() / len(df)
        err_log.append(f"hrfco_{river_code}_river : {inf_ratio :.2f}")

    print("hrfco_river.py done")
    return err_log


if __name__ == "__main__":
    ...
