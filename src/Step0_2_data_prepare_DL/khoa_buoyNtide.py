import sys
import json
import requests
import sqlalchemy
import pandas as pd

from utils import upsert_dataframe_to_db
from omegaconf import OmegaConf


def generate_csv_khoa_buoyNtide_DL(
    cfg: OmegaConf, dbConnection: sqlalchemy.engine.base.Connection
):
    service_keys = cfg.service_keys["khoa_buoyNtide"]
    """
    조사원 조위관측소 (1분 간격)
    인천 DT_0001 >> tideObs
    장항 DT_0024 >> tideObs
    통영 DT_0014 >> tideObs
    조사원 해양관측부이 (10분 간격)
    통영 KG_0025 >> tidalBuWind, tidalBuAirPres, obsWaveHight
    # FIXME: 가정: 1 station에서 1개 target만 수집
    """
    # obsWaveHight
    prefix = f"http://www.khoa.go.kr/api/oceangrid/obsWaveHight/search.do?ServiceKey={service_keys[0]}&ObsCode="
    targets = []
    for site in cfg.stations:
        targets.extend(cfg.data_resources[site]["khoa_buoyNtide"])
    targets = [item for item in targets if item is not None]
    stations = [
        site
        for site in cfg.stations
        if len(cfg.data_resources[site]["khoa_buoyNtide"]) > 0
    ]

    # api로 에러없이 자료 받았지만 시간이 비어있는 경우가 있었음
    # 아래 두 변수는 빈 시간체크하려는 변수. TODO: 다른 이유로 시간이 비어있었을지도?
    indices_mustHave = pd.date_range(
        start=pd.to_datetime(cfg.dates_lagging[-1], format="%Y%m%d%H%M"),
        end=pd.to_datetime(cfg.str_date_ymdhm, format="%Y%m%d%H%M"),
        freq="H",
    )
    indices_mustHave_future = pd.date_range(
        start=pd.to_datetime(cfg.str_date_ymdhm, format="%Y%m%d%H%M"),
        end=pd.to_datetime(cfg.dates_pred[-1], format="%Y%m%d%H%M"),
        freq="H",
        inclusive="right",
    )

    # 다음날 00시 포함하려면 lagging 기간 + 1일(오늘)것 해야함.
    # 과거자료 비는게 있어서
    days = sorted(cfg.dates_lagging + [cfg.str_date_ymdhm])

    for station, target in zip(stations, targets):
        # 한 지점에서 여러 날 수집
        # 일단위로 입력해야함.
        urls = [f"{prefix}{target}&Date={day[:-4]}&ResultType=json" for day in days]
        oWHs = []
        for url in urls:
            response = requests.get(url, timeout=30)
            content = json.loads(response.text)

            try:
                oWH = pd.DataFrame(content["result"]["data"])
                # drop_index = []
                # for i in range(len(oWH)):
                #     # 10분간격 아닌 자료 제거
                #     if oWH["record_time"].iloc[i][-2:] != "00":
                #         drop_index.append(i)
                #     # 초 추가
                #     oWH["record_time"].iloc[i] = oWH["record_time"].iloc[i] + ":00"
                # oWH.drop(drop_index, inplace=True)
                oWH.rename(columns={"record_time": "timestamp"}, inplace=True)
                oWH.rename(columns={"wave_height": "khoa_wh"}, inplace=True)
                oWH = oWH[["timestamp", "khoa_wh"]]
                oWH["timestamp"] = pd.to_datetime(oWH["timestamp"])
                oWH = oWH.set_index("timestamp")
                oWH.sort_index(inplace=True)
                oWH["khoa_wh"] = oWH["khoa_wh"].astype("float")
                oWH["khoa_wh"] = oWH["khoa_wh"].interpolate()
                oWH = oWH.resample(rule=cfg.granularity).last()
            except (
                KeyError
            ):  # except KeyError:라고 하면 어디서 KeyError가 발생했는지 알 수 없음
                # 다만, 경험에 의해서 dataframe에 원하는 키가 없으면 발생할 것임.
                print(f"KeyError @ khoa_buoyNtide.py {station} wave height api")
                indices = pd.date_range(
                    # hour는 없어야함
                    start=pd.to_datetime(days[0][:-2], format="%Y%m%d%H"),
                    end=pd.to_datetime(days[-1][:-2], format="%Y%m%d%H"),
                    freq=cfg.granularity,
                )
                oWH = pd.DataFrame(index=indices)
                oWH["khoa_wh"] = -99

            oWHs.append(oWH)

        oWH = pd.concat(oWHs, axis=0)
        oWH = oWH[~oWH.index.duplicated(keep="last")]
        oWH.sort_index(inplace=True)

        # drop future times
        to_drop = oWH.index > pd.to_datetime(cfg.str_date_ymdhm, format="%Y%m%d%H%M")
        oWH = oWH.drop(oWH[to_drop].index)
        oWH.rename(columns={"khoa_wh": "value"}, inplace=True)

        # 예외처리: 비어서 들어오는시간 -99로 채우기
        for idx in indices_mustHave:
            if idx not in oWH.index:
                print("There was hidden missing time @ khoa_buoyNtide.py wh")
                oWH.loc[idx] = -99
        oWH.sort_index(inplace=True)  # 추가했으니 다시 정렬

        # 다 합치고 난 뒤 체크
        if oWH["value"].isna().any():
            oWH["value"].fillna(-99, inplace=True)
            print(f"khoa_buoyNtide.py_{station} wave height api 일부 결측")
            # logger(date, f"khoa_buoyNtide.py_{site} wave height api 일부 결측")

        oWH["item_code"] = "khoa_wh"
        oWH["source"] = "khoa_wh"
        oWH["obs_post_id"] = target
        oWH.reset_index(inplace=True)
        oWH.rename(columns={"index": "timestamp"}, inplace=True)

        # save to db
        upsert_dataframe_to_db(oWH, cfg.input_table_name, dbConnection)

    # tidalBuWind
    prefix = f"http://www.khoa.go.kr/api/oceangrid/tidalBuWind/search.do?ServiceKey={service_keys[0]}&ObsCode="
    for station, target in zip(stations, targets):
        # 한 지점에서 여러 날 수집
        urls = [f"{prefix}{target}&Date={day[:-4]}&ResultType=json" for day in days]
        tWSs = []
        for url in urls:
            response = requests.get(url, timeout=30)
            content = json.loads(response.text)

            try:
                tWS = pd.DataFrame(content["result"]["data"])
                drop_index = []  # 정시 자료만 추출. 평균내고 그런거 안함
                # for i in range(len(tWS)):
                #     if tWS["record_time"].iloc[i][-5:-3] != "00":
                #         drop_index.append(i)
                tWS.drop("wind_dir", axis=1, inplace=True)
                # tWS.drop(drop_index, inplace=True)
                tWS.rename(columns={"record_time": "timestamp"}, inplace=True)
                tWS.rename(columns={"wind_speed": "khoa_ws"}, inplace=True)
                tWS = tWS[["timestamp", "khoa_ws"]]
                tWS["timestamp"] = pd.to_datetime(tWS["timestamp"])
                tWS = tWS.set_index("timestamp")
                tWS.sort_index(inplace=True)
                tWS["khoa_ws"] = tWS["khoa_ws"].astype("float")
                tWS["khoa_ws"] = tWS["khoa_ws"].interpolate()
                tWS = tWS.resample(rule=cfg.granularity).last()
            except KeyError:
                print(f"KeyError @ khoa_buoyNtide.py {station} wind speed api")
                indices = pd.date_range(
                    # hour는 없어야함
                    start=pd.to_datetime(days[0][:-2], format="%Y%m%d%H"),
                    end=pd.to_datetime(days[-1][:-2], format="%Y%m%d%H"),
                    freq=cfg.granularity,
                )
                tWS = pd.DataFrame(index=indices)
                tWS["khoa_ws"] = -99

            tWSs.append(tWS)

        tWS = pd.concat(tWSs, axis=0)
        tWS = tWS[~tWS.index.duplicated(keep="last")]
        tWS.sort_index(inplace=True)

        # drop future times
        to_drop = tWS.index > pd.to_datetime(cfg.str_date_ymdhm, format="%Y%m%d%H%M")
        tWS = tWS.drop(tWS[to_drop].index)
        tWS.rename(columns={"khoa_ws": "value"}, inplace=True)

        # 예외처리: 비어서 들어오는시간 -99로 채우기
        for idx in indices_mustHave:
            if idx not in tWS.index:
                print("There was hidden missing time @ khoa_buoyNtide.py ws")
                tWS.loc[idx] = -99
        tWS.sort_index(inplace=True)  # 추가했으니 다시 정렬

        # 다 합치고 난 뒤 체크
        if tWS["value"].isna().any():
            tWS["value"].fillna(-99, inplace=True)
            print(f"khoa_buoyNtide.py_{station} wind speed api 일부 결측")
            # logger(date, f"khoa_buoyNtide.py_{site} wind speed api 일부 결측")

        tWS["item_code"] = "khoa_ws"
        tWS["source"] = "khoa_ws"
        tWS["obs_post_id"] = target
        tWS.reset_index(inplace=True)
        tWS.rename(columns={"index": "timestamp"}, inplace=True)

        # save to db
        upsert_dataframe_to_db(tWS, cfg.input_table_name, dbConnection)

    # tidalBuAirPres
    prefix = f"http://www.khoa.go.kr/api/oceangrid/tidalBuAirPres/search.do?ServiceKey={service_keys[0]}&ObsCode="
    for station, target in zip(stations, targets):
        # 한 지점에서 여러 날 수집
        urls = [f"{prefix}{target}&Date={day[:-4]}&ResultType=json" for day in days]
        tAPs = []
        for url in urls:
            response = requests.get(url, timeout=30)
            content = json.loads(response.text)

            try:
                tAP = pd.DataFrame(content["result"]["data"])
                # drop_index = []  # 정시 자료만 추출. 평균내고 그런거 안함
                # for i in range(len(tAP)):
                #     if tAP["record_time"].iloc[i][-5:-3] != "00":
                #         drop_index.append(i)
                # tAP.drop(drop_index, inplace=True)
                tAP.rename(columns={"record_time": "timestamp"}, inplace=True)
                tAP.rename(columns={"air_pres": "khoa_ap"}, inplace=True)
                tAP = tAP[["timestamp", "khoa_ap"]]
                tAP["timestamp"] = pd.to_datetime(tAP["timestamp"])
                tAP = tAP.set_index("timestamp")
                tAP.sort_index(inplace=True)
                tAP["khoa_ap"] = tAP["khoa_ap"].astype("float")
                tAP["khoa_ap"] = tAP["khoa_ap"].interpolate()
                tAP = tAP.resample(rule=cfg.granularity).last()
            except KeyError:
                print(
                    f"KeyError @ khoa_buoyNtide.py {station} atmospheric pressure api"
                )
                indices = pd.date_range(
                    # hour는 없어야함
                    start=pd.to_datetime(days[0][:-2], format="%Y%m%d%H"),
                    end=pd.to_datetime(days[-1][:-2], format="%Y%m%d%H"),
                    freq=cfg.granularity,
                )
                tAP = pd.DataFrame(index=indices)
                tAP["khoa_ap"] = -99

            tAPs.append(tAP)

        tAP = pd.concat(tAPs, axis=0)
        tAP = tAP[~tAP.index.duplicated(keep="last")]
        tAP.sort_index(inplace=True)

        # drop future times
        to_drop = tAP.index > pd.to_datetime(cfg.str_date_ymdhm, format="%Y%m%d%H%M")
        tAP = tAP.drop(tAP[to_drop].index)
        tAP.rename(columns={"khoa_ap": "value"}, inplace=True)

        # 예외처리: 비어서 들어오는시간 -99로 채우기
        for idx in indices_mustHave:
            if idx not in tAP.index:
                print("There was hidden missing time @ khoa_buoyNtide.py ap")
                tAP.loc[idx] = -99
        tAP.sort_index(inplace=True)  # 추가했으니 다시 정렬

        # 다 합치고 난 뒤 체크
        if tAP["value"].isna().any():
            tAP["value"].fillna(-99, inplace=True)
            print(f"khoa_buoyNtide.py_{station} atmospheric pressure api 일부 결측")
            # logger(date, f"khoa_buoyNtide.py_{site} atmospheric pressure api 일부 결측")

        tAP["item_code"] = "khoa_ap"
        tAP["source"] = "khoa_ap"
        tAP["obs_post_id"] = target
        tAP.reset_index(inplace=True)
        tAP.rename(columns={"index": "timestamp"}, inplace=True)

        # save to db
        upsert_dataframe_to_db(tAP, cfg.input_table_name, dbConnection)

    # buoy자료 수집 완료 ===============================================
    # tide observatory 자료 수집 시작 ==================================

    # tideObs
    prefix = f"http://www.khoa.go.kr/api/oceangrid/tideObs/search.do?ServiceKey={service_keys[1]}&ObsCode="
    targets = [cfg.data_resources[site]["tide_station"] for site in cfg.stations]
    for code in targets:
        assert code is not None, "tide station must be designated!"
    stations = [
        site
        for site in cfg.stations
        if cfg.data_resources[site]["tide_station"] is not None
    ]
    # 가정: 1 station에서 1개 target만 수집

    for station, target in zip(stations, targets):
        # 한 지점에서 여러 날 수집
        urls = [f"{prefix}{target}&Date={day[:-4]}&ResultType=json" for day in days]
        tides = []
        for url in urls:
            response = requests.get(url, timeout=30)
            content = json.loads(response.text)

            try:
                tide = pd.DataFrame(content["result"]["data"])
                # drop_index = []
                # for i in range(len(tide)):
                #     # 10분간격 아닌 자료 제거
                #     if tide["record_time"].iloc[i][-2:] != "00":
                #         drop_index.append(i)
                # tide.drop(drop_index, inplace=True)
                tide.rename(columns={"record_time": "timestamp"}, inplace=True)
                tide.rename(columns={"tide_level": "khoa_tide"}, inplace=True)
                tide = tide[["timestamp", "khoa_tide"]]
                tide["timestamp"] = pd.to_datetime(tide["timestamp"])
                tide = tide.set_index("timestamp")
                tide.sort_index(inplace=True)
                tide["khoa_tide"] = tide["khoa_tide"].astype("float")
                tide["khoa_tide"] = tide["khoa_tide"].interpolate()
                tide = tide.resample(
                    rule=cfg.granularity
                ).last()  # FIXME 1시간 중에서 가장 늦은 59분걸 택하는 이유는?
            except (
                KeyError
            ):  # except KeyError:라고 하면 어디서 KeyError가 발생했는지 알 수 없음
                # 다만, 경험에 의해서 dataframe에 원하는 키가 없으면 발생할 것임.
                print(f"KeyError @ khoa_buoyNtide.py {station} tide api")
                indices = pd.date_range(
                    # hour는 없어야함
                    start=pd.to_datetime(days[0][:-2], format="%Y%m%d%H"),
                    end=pd.to_datetime(days[-1][:-2], format="%Y%m%d%H"),
                    freq=cfg.granularity,
                )
                tide = pd.DataFrame(index=indices)
                tide["khoa_tide"] = -99

            tides.append(tide)

        tide = pd.concat(tides, axis=0)
        tide = tide[~tide.index.duplicated(keep="last")]
        tide.sort_index(inplace=True)

        # drop future times
        to_drop = tide.index > pd.to_datetime(cfg.str_date_ymdhm, format="%Y%m%d%H%M")
        tide = tide.drop(tide[to_drop].index)
        tide.rename(columns={"khoa_tide": "value"}, inplace=True)

        # 예외처리: 비어서 들어오는시간 -99로 채우기
        for idx in indices_mustHave:
            if idx not in tide.index:
                print("There was hidden missing time @ khoa_buoyNtide.py tide")
                tide.loc[idx] = -99
        tide.sort_index(inplace=True)  # 추가했으니 다시 정렬

        # 다 합치고 난 뒤 체크
        if tide["value"].isna().any():
            tide["value"].fillna(-99, inplace=True)
            print(f"khoa_buoyNtide.py_{station} tide api 일부 결측")
            # logger(date, f"khoa_buoyNtide.py_{site} tide api 일부 결측")

        tide["item_code"] = "khoa_tide"
        tide["source"] = "khoa_tide"
        tide["obs_post_id"] = cfg.data_resources[station]["tide_station"]
        tide.reset_index(inplace=True)
        tide.rename(columns={"index": "timestamp"}, inplace=True)

        # save to db
        upsert_dataframe_to_db(tide, cfg.input_table_name, dbConnection)

    # tideObsPre
    prefix = f"http://www.khoa.go.kr/api/oceangrid/tideObsPre/search.do?ServiceKey={service_keys[1]}&ObsCode="
    targets = [cfg.data_resources[site]["tide_station"] for site in cfg.stations]
    for code in targets:
        assert code is not None, "tide station must be designated!"
    stations = [
        site
        for site in cfg.stations
        if cfg.data_resources[site]["tide_station"] is not None
    ]
    # 가정: 1 station에서 1개 target만 수집

    # 다음날 00시 포함하려면 lagging 기간 + 1일(오늘)것 해야함.
    # 예측조위는 미래것도 가져와야함
    days = sorted(cfg.dates_lagging + [cfg.str_date_ymdhm] + cfg.dates_pred)
    for station, target in zip(stations, targets):
        # 한 지점에서 여러 날 수집
        urls = [f"{prefix}{target}&Date={day[:-4]}&ResultType=json" for day in days]
        tide_pres = []
        for url in urls:
            response = requests.get(url, timeout=30)
            content = json.loads(response.text)

            try:
                tide_pre = pd.DataFrame(content["result"]["data"])
                # drop_index = []
                # for i in range(len(tide_pre)):
                #     # 10분간격 아닌 자료 제거
                #     if tide_pre["record_time"].iloc[i][-2:] != "00":
                #         drop_index.append(i)
                # tide_pre.drop(drop_index, inplace=True)
                tide_pre.rename(columns={"record_time": "timestamp"}, inplace=True)
                tide_pre.rename(columns={"tide_level": "khoa_tide_astro"}, inplace=True)
                tide_pre = tide_pre[["timestamp", "khoa_tide_astro"]]
                tide_pre["timestamp"] = pd.to_datetime(tide_pre["timestamp"])
                tide_pre = tide_pre.set_index("timestamp")
                tide_pre.sort_index(inplace=True)
                tide_pre["khoa_tide_astro"] = tide_pre["khoa_tide_astro"].astype(
                    "float"
                )
                tide_pre["khoa_tide_astro"] = tide_pre["khoa_tide_astro"].interpolate()
                tide_pre = tide_pre.resample(rule=cfg.granularity).last()
            except (
                KeyError
            ):  # except KeyError:라고 하면 어디서 KeyError가 발생했는지 알 수 없음
                # 다만, 경험에 의해서 dataframe에 원하는 키가 없으면 발생할 것임.
                print(f"KeyError @ khoa_buoyNtide.py {station} tide_pre api")
                indices = pd.date_range(
                    # hour는 없어야함
                    start=pd.to_datetime(days[0][:-2], format="%Y%m%d%H"),
                    end=pd.to_datetime(days[-1][:-2], format="%Y%m%d%H"),
                    freq=cfg.granularity,
                )
                tide_pre = pd.DataFrame(index=indices)
                tide_pre["khoa_tide_astro"] = -99

            tide_pres.append(tide_pre)

        tide_pre = pd.concat(tide_pres, axis=0)
        tide_pre = tide_pre[~tide_pre.index.duplicated(keep="last")]
        tide_pre.sort_index(inplace=True)

        # 예측조위는 가장 나중 예측시점보다 더 미래를 drop!
        to_drop = tide_pre.index > pd.to_datetime(days[-1], format="%Y%m%d%H%M")
        tide_pre = tide_pre.drop(tide_pre[to_drop].index)
        tide_pre.rename(columns={"khoa_tide_astro": "value"}, inplace=True)

        # 예외처리: 비어서 들어오는시간 -99로 채우기
        for idx in indices_mustHave_future:
            if idx not in tide_pre.index:
                print("There was hidden missing time @ khoa_buoyNtide.py Astro")
                tide_pre.loc[idx] = -99
        tide_pre.sort_index(inplace=True)  # 추가했으니 다시 정렬

        # 다 합치고 난 뒤 체크
        if tide_pre["value"].isna().any():
            tide_pre["value"].fillna(-99, inplace=True)
            print(f"khoa_buoyNtide.py_{station} tide_pre api 일부 결측")
            # logger(date, f"khoa_buoyNtide.py_{site} tide_pre api 일부 결측")

        tide_pre["item_code"] = "khoa_tide_astro"
        tide_pre["source"] = "khoa_tide_astro"
        tide_pre["obs_post_id"] = cfg.data_resources[station]["tide_station"]
        tide_pre.reset_index(inplace=True)
        tide_pre.rename(columns={"index": "timestamp"}, inplace=True)

        # save to db
        upsert_dataframe_to_db(tide_pre, cfg.input_table_name, dbConnection)

    print("khoa_buoyNtide.py done")


if __name__ == "__main__":
    generate_csv_khoa_buoyNtide_DL(sys.argv[1])
