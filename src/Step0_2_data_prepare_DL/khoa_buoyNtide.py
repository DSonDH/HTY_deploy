import sys
import json
import requests
import sqlalchemy
import pandas as pd
import numpy as np

from utils import upsert_dataframe_to_db
from omegaconf import OmegaConf


def generate_csv_khoa_buoyNtide_DL(
    cfg: OmegaConf, dbConnection: sqlalchemy.engine.base.Connection
):
    err_log = []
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
    for station in cfg.stations:
        if len(cfg.data_resources[station]["khoa_buoyNtide"]) > 0:
            for target in cfg.data_resources[station]["khoa_buoyNtide"]:
                targets.append((station, target))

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

    for station, target in targets:
        # 한 지점에서 여러 날 수집
        # 일단위로 입력해야함.
        urls = [f"{prefix}{target}&Date={day[:-4]}&ResultType=json" for day in days]
        oWHs = []
        for url in urls:
            response = requests.get(url, timeout=30)
            content = json.loads(response.text)

            try:
                # 예외상황: content["result"]가 'error': 'No search data' 인 경우

                oWH = pd.DataFrame(content["result"]["data"])
                oWH.rename(columns={"record_time": "timestamp"}, inplace=True)
                oWH.rename(columns={"wave_height": "khoa_wh"}, inplace=True)
                oWH = oWH[["timestamp", "khoa_wh"]]
                oWH["timestamp"] = pd.to_datetime(oWH["timestamp"])
                oWH = oWH.set_index("timestamp")
                oWH.sort_index(inplace=True)
                oWH["khoa_wh"] = oWH["khoa_wh"].astype("float")
                oWH["khoa_wh"] = oWH["khoa_wh"].interpolate()
                oWH = oWH.resample(rule=cfg.granularity).last()

                if oWH["khoa_wh"].isna().any():
                    oWH["khoa_wh"].fillna(-np.inf, inplace=True)
                    print(f"khoa_buoyNtide.py_{station}_{target} wave height api 일부 결측")

            except KeyError:
                print(
                    f"Error @ khoa_buoyNtide.py {station}_{target} wave height api : {content['result']}"
                )
                indices = pd.date_range(
                    # hour는 없어야함
                    start=pd.to_datetime(days[0][:-2], format="%Y%m%d%H"),
                    end=pd.to_datetime(days[-1][:-2], format="%Y%m%d%H"),
                    freq=cfg.granularity,
                )
                oWH = pd.DataFrame(index=indices)
                oWH["khoa_wh"] = -np.inf

            oWHs.append(oWH)

        oWH = pd.concat(oWHs, axis=0)
        oWH = oWH[~oWH.index.duplicated(keep="last")]
        oWH.sort_index(inplace=True)

        # drop future times
        to_drop = oWH.index > pd.to_datetime(cfg.str_date_ymdhm, format="%Y%m%d%H%M")
        oWH = oWH.drop(oWH[to_drop].index)
        oWH.rename(columns={"khoa_wh": "value"}, inplace=True)

        # 예외처리: 비어서 들어오는시간 -np.inf로 채우기
        for idx in indices_mustHave:
            if idx not in oWH.index:
                print("There was hidden missing time @ khoa_buoyNtide.py wh")
                oWH.loc[idx] = -np.inf
        oWH.sort_index(inplace=True)  # 추가했으니 다시 정렬

        oWH["item_code"] = "khoa_wh"
        oWH["source"] = "khoa_wh"
        oWH["obs_post_id"] = target
        oWH.reset_index(inplace=True)
        oWH.rename(columns={"index": "timestamp"}, inplace=True)

        # save to db
        upsert_dataframe_to_db(oWH, cfg.input_table_name, dbConnection)

        # record nan ratio for debugging
        inf_ratio = (oWH["value"] == -np.inf).sum() / len(oWH)
        err_log.append(
            f"khoa_buoy_{cfg.data_resources[station]['khoa_buoyNtide']}_wh : {inf_ratio :.2f}"
        )

    # tidalBuWind
    prefix = f"http://www.khoa.go.kr/api/oceangrid/tidalBuWind/search.do?ServiceKey={service_keys[0]}&ObsCode="
    for station, target in targets:
        # 한 지점에서 여러 날 수집
        urls = [f"{prefix}{target}&Date={day[:-4]}&ResultType=json" for day in days]
        tWSs = []
        for url in urls:
            response = requests.get(url, timeout=30)
            content = json.loads(response.text)

            try:
                tWS = pd.DataFrame(content["result"]["data"])
                tWS.drop("wind_dir", axis=1, inplace=True)
                tWS.rename(columns={"record_time": "timestamp"}, inplace=True)
                tWS.rename(columns={"wind_speed": "khoa_ws"}, inplace=True)
                tWS = tWS[["timestamp", "khoa_ws"]]
                tWS["timestamp"] = pd.to_datetime(tWS["timestamp"])
                tWS = tWS.set_index("timestamp")
                tWS.sort_index(inplace=True)
                tWS["khoa_ws"] = tWS["khoa_ws"].astype("float")
                tWS["khoa_ws"] = tWS["khoa_ws"].interpolate()
                tWS = tWS.resample(rule=cfg.granularity).last()

                if tWS["khoa_ws"].isna().any():
                    tWS["khoa_ws"].fillna(-np.inf, inplace=True)
                    print(f"khoa_buoyNtide.py_{station} wind speed api 일부 결측")

            except KeyError:
                print(
                    f"Error @ khoa_buoyNtide.py {station} wind speed api : {content['result']}"
                )

                indices = pd.date_range(
                    # hour는 없어야함
                    start=pd.to_datetime(days[0][:-2], format="%Y%m%d%H"),
                    end=pd.to_datetime(days[-1][:-2], format="%Y%m%d%H"),
                    freq=cfg.granularity,
                )
                tWS = pd.DataFrame(index=indices)
                tWS["khoa_ws"] = -np.inf

            tWSs.append(tWS)

        tWS = pd.concat(tWSs, axis=0)
        tWS = tWS[~tWS.index.duplicated(keep="last")]
        tWS.sort_index(inplace=True)

        # drop future times
        to_drop = tWS.index > pd.to_datetime(cfg.str_date_ymdhm, format="%Y%m%d%H%M")
        tWS = tWS.drop(tWS[to_drop].index)
        tWS.rename(columns={"khoa_ws": "value"}, inplace=True)

        # 예외처리: 비어서 들어오는시간 -np.inf로 채우기
        for idx in indices_mustHave:
            if idx not in tWS.index:
                print("There was hidden missing time @ khoa_buoyNtide.py ws")
                tWS.loc[idx] = -np.inf
        tWS.sort_index(inplace=True)  # 추가했으니 다시 정렬

        tWS["item_code"] = "khoa_ws"
        tWS["source"] = "khoa_ws"
        tWS["obs_post_id"] = target
        tWS.reset_index(inplace=True)
        tWS.rename(columns={"index": "timestamp"}, inplace=True)

        # save to db
        upsert_dataframe_to_db(tWS, cfg.input_table_name, dbConnection)

        # record nan ratio for debugging
        inf_ratio = (tWS["value"] == -np.inf).sum() / len(tWS)
        err_log.append(
            f"khoa_buoy_{cfg.data_resources[station]['khoa_buoyNtide']}_ws : {inf_ratio :.2f}"
        )

    # AP
    prefix = f"http://www.khoa.go.kr/api/oceangrid/tidalBuAirPres/search.do?ServiceKey={service_keys[0]}&ObsCode="
    for station, target in targets:
        # 한 지점에서 여러 날 수집
        urls = [f"{prefix}{target}&Date={day[:-4]}&ResultType=json" for day in days]
        tAPs = []
        for url in urls:
            response = requests.get(url, timeout=30)
            content = json.loads(response.text)

            try:
                tAP = pd.DataFrame(content["result"]["data"])
                tAP.rename(columns={"record_time": "timestamp"}, inplace=True)
                tAP.rename(columns={"air_pres": "khoa_ap"}, inplace=True)
                tAP = tAP[["timestamp", "khoa_ap"]]
                tAP["timestamp"] = pd.to_datetime(tAP["timestamp"])
                tAP = tAP.set_index("timestamp")
                tAP.sort_index(inplace=True)
                tAP["khoa_ap"] = tAP["khoa_ap"].astype("float")
                tAP["khoa_ap"] = tAP["khoa_ap"].interpolate()
                tAP = tAP.resample(rule=cfg.granularity).last()

                if tAP["khoa_ap"].isna().any():
                    tAP["khoa_ap"].fillna(-np.inf, inplace=True)
                    print(
                        f"khoa_buoyNtide.py_{station} atmospheric pressure api 일부 결측"
                    )

            except KeyError:
                print(
                    f"Error @ khoa_buoyNtide.py {station} atmospheric pressure api: {content['result']}"
                )

                indices = pd.date_range(
                    # hour는 없어야함
                    start=pd.to_datetime(days[0][:-2], format="%Y%m%d%H"),
                    end=pd.to_datetime(days[-1][:-2], format="%Y%m%d%H"),
                    freq=cfg.granularity,
                )
                tAP = pd.DataFrame(index=indices)
                tAP["khoa_ap"] = -np.inf

            tAPs.append(tAP)

        tAP = pd.concat(tAPs, axis=0)
        tAP = tAP[~tAP.index.duplicated(keep="last")]
        tAP.sort_index(inplace=True)

        # drop future times
        to_drop = tAP.index > pd.to_datetime(cfg.str_date_ymdhm, format="%Y%m%d%H%M")
        tAP = tAP.drop(tAP[to_drop].index)
        tAP.rename(columns={"khoa_ap": "value"}, inplace=True)

        # 예외처리: 비어서 들어오는시간 -np.inf로 채우기
        for idx in indices_mustHave:
            if idx not in tAP.index:
                print("There was hidden missing time @ khoa_buoyNtide.py ap")
                tAP.loc[idx] = -np.inf
        tAP.sort_index(inplace=True)  # 추가했으니 다시 정렬

        tAP["item_code"] = "khoa_ap"
        tAP["source"] = "khoa_ap"
        tAP["obs_post_id"] = target
        tAP.reset_index(inplace=True)
        tAP.rename(columns={"index": "timestamp"}, inplace=True)

        # save to db
        upsert_dataframe_to_db(tAP, cfg.input_table_name, dbConnection)

        # record nan ratio for debugging
        inf_ratio = (tAP["value"] == -np.inf).sum() / len(tAP)
        err_log.append(
            f"khoa_buoy_{cfg.data_resources[station]['khoa_buoyNtide']}_ap : {inf_ratio :.2f}"
        )

    # buoy자료 수집 완료 ===============================================
    # tide observatory 자료 수집 시작 ==================================

    # tideObs
    prefix = f"http://www.khoa.go.kr/api/oceangrid/tideObs/search.do?ServiceKey={service_keys[1]}&ObsCode="
    targets = []
    for site in cfg.stations:
        assert len([cfg.data_resources[site]["tide_station"]]) == 1
        targets.append(cfg.data_resources[site]["tide_station"])

    for code in targets:
        assert code is not None, "tide station must be designated!"
    stations = [
        site
        for site in cfg.stations
        if cfg.data_resources[site]["tide_station"] is not None
    ]
    # 가정: 1 station에서 1개 target만 수집
    # tideObs랑 tidePred랑 예측시간 길이만큼 수집을 해야할거같은데
    # 둘이 묶어서 수정할 수 있나?
    days = sorted(cfg.dates_lagging + [cfg.str_date_ymdhm] + cfg.dates_pred)
    for station, target in zip(stations, targets):
        # 한 지점에서 여러 날 수집
        urls = [f"{prefix}{target}&Date={day[:-4]}&ResultType=json" for day in days]
        tides = []
        for url in urls:
            response = requests.get(url, timeout=30)
            content = json.loads(response.text)

            try:
                tide = pd.DataFrame(content["result"]["data"])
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

                if tide["khoa_tide"].isna().any():
                    tide["khoa_tide"].fillna(-np.inf, inplace=True)
                    print(f"khoa_buoyNtide.py_{station} tide api 일부 결측")

            except KeyError:
                print(
                    f"Error @ khoa_buoyNtide.py {station} tide api: {content['result']}"
                )

                indices = pd.date_range(
                    # hour는 없어야함
                    start=pd.to_datetime(days[0][:-2], format="%Y%m%d%H"),
                    end=pd.to_datetime(days[-1][:-2], format="%Y%m%d%H"),
                    freq=cfg.granularity,
                )
                tide = pd.DataFrame(index=indices)
                tide["khoa_tide"] = -np.inf

            tides.append(tide)

        tide = pd.concat(tides, axis=0)
        tide = tide[~tide.index.duplicated(keep="last")]
        tide.sort_index(inplace=True)

        # 실측조위 기준시간 23시까지의 자료(미래일지도)도 db에 넣기 : 성능평가 시 사용
        
        tide.rename(columns={"khoa_tide": "value"}, inplace=True)

        # 예외처리: 비어서 들어오는시간 -np.inf로 채우기
        for idx in indices_mustHave:
            if idx not in tide.index:
                print("There was hidden missing time @ khoa_buoyNtide.py tide")
                tide.loc[idx] = -np.inf
        tide.sort_index(inplace=True)  # 추가했으니 다시 정렬

        tide["item_code"] = "khoa_tide"
        tide["source"] = "khoa_tide"
        tide["obs_post_id"] = cfg.data_resources[station]["tide_station"]
        tide.reset_index(inplace=True)
        tide.rename(columns={"index": "timestamp"}, inplace=True)

        # save to db
        upsert_dataframe_to_db(tide, cfg.input_table_name, dbConnection)

        # record nan ratio for debugging
        inf_ratio = (tide["value"] == -np.inf).sum() / len(tide)
        err_log.append(
            f"khoa_buoy_{cfg.data_resources[station]['tide_station']}_tide : {inf_ratio :.2f}"
        )

    # tideObsPre
    prefix = f"http://www.khoa.go.kr/api/oceangrid/tideObsPre/search.do?ServiceKey={service_keys[1]}&ObsCode="
    # 위에서 assert로 검사했으므로 여기선 생략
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
    for station, target in zip(stations, targets):
        # 한 지점에서 여러 날 수집
        urls = [f"{prefix}{target}&Date={day[:-4]}&ResultType=json" for day in days]
        tide_pres = []
        for url in urls:
            response = requests.get(url, timeout=30)
            content = json.loads(response.text)

            try:
                tide_pre = pd.DataFrame(content["result"]["data"])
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

                if tide_pre["khoa_tide_astro"].isna().any():
                    tide_pre["khoa_tide_astro"].fillna(-np.inf, inplace=True)
                    print(f"khoa_buoyNtide.py_{station} tide_pre api 일부 결측")

            except KeyError:
                print(
                    f"Error @ khoa_buoyNtide.py {station} tide_pre api: {content['result']}"
                )
                indices = pd.date_range(
                    # hour는 없어야함
                    start=pd.to_datetime(days[0][:-2], format="%Y%m%d%H"),
                    end=pd.to_datetime(days[-1][:-2], format="%Y%m%d%H"),
                    freq=cfg.granularity,
                )
                tide_pre = pd.DataFrame(index=indices)
                tide_pre["khoa_tide_astro"] = -np.inf

            tide_pres.append(tide_pre)

        tide_pre = pd.concat(tide_pres, axis=0)
        tide_pre = tide_pre[~tide_pre.index.duplicated(keep="last")]
        tide_pre.sort_index(inplace=True)

        # 예측조위는 가장 나중 예측시점보다 더 미래를 drop!
        to_drop = tide_pre.index > pd.to_datetime(days[-1], format="%Y%m%d%H%M")
        tide_pre = tide_pre.drop(tide_pre[to_drop].index)
        tide_pre.rename(columns={"khoa_tide_astro": "value"}, inplace=True)

        # 예외처리: 비어서 들어오는시간 -np.inf로 채우기
        for idx in indices_mustHave_future:
            if idx not in tide_pre.index:
                print("There was hidden missing time @ khoa_buoyNtide.py Astro")
                tide_pre.loc[idx] = -np.inf
        tide_pre.sort_index(inplace=True)  # 추가했으니 다시 정렬

        tide_pre["item_code"] = "khoa_tide_astro"
        tide_pre["source"] = "khoa_tide_astro"
        tide_pre["obs_post_id"] = cfg.data_resources[station]["tide_station"]
        tide_pre.reset_index(inplace=True)
        tide_pre.rename(columns={"index": "timestamp"}, inplace=True)

        # save to db
        upsert_dataframe_to_db(tide_pre, cfg.input_table_name, dbConnection)

        # record nan ratio for debugging
        inf_ratio = (tide_pre["value"] == -np.inf).sum() / len(tide_pre)
        err_log.append(
            f"khoa_buoy_{cfg.data_resources[station]['tide_station']}_tidePre : {inf_ratio :.2f}"
        )

    print("khoa_buoyNtide.py done")
    return err_log


if __name__ == "__main__":
    generate_csv_khoa_buoyNtide_DL(sys.argv[1])
