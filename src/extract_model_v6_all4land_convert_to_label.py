import os
import csv
import logging
import pandas as pd

from datetime import datetime
from collections import defaultdict

class ThresholdInfo:
    def __init__(self):
        self.zone_no = None
        self.zone_nm = None
        self.msfrtn_se = None
        self.oc_artcl_se = None
        self.obsvtr_id = None
        self.sort_no = None
        self.obsvtr_nm = None
        self.obsvtr_knd = None
        self.lat = None
        self.lon = None
        self.tdlv_obsvtr_id = None
        self.predc_arcsr_obsvtr_id = None
        self.predc_wtem_obsvtr_id = None
        self.wind_obsvtr_id = None
        self.wv_obsvtr_id = None
        self.stts_24hr = None
        self.stts_48hr = None
        self.threshold_se = None
        self.threshold_bgng = None
        self.threshold_end = None
        self.job_ymd = None

    def get_job_ymd(self):
        return self.job_ymd

    def set_job_ymd(self, job_ymd):
        self.job_ymd = job_ymd

    def get_zone_no(self):
        return self.zone_no

    def set_zone_no(self, zone_no):
        self.zone_no = zone_no

    def get_zone_nm(self):
        return self.zone_nm

    def set_zone_nm(self, zone_nm):
        self.zone_nm = zone_nm

    def get_msfrtn_se(self):
        return self.msfrtn_se

    def set_msfrtn_se(self, msfrtn_se):
        self.msfrtn_se = msfrtn_se

    def get_oc_artcl_se(self):
        return self.oc_artcl_se

    def set_oc_artcl_se(self, oc_artcl_se):
        self.oc_artcl_se = oc_artcl_se

    def get_obsvtr_id(self):
        return self.obsvtr_id

    def set_obsvtr_id(self, obsvtr_id):
        self.obsvtr_id = obsvtr_id

    def get_sort_no(self):
        return self.sort_no

    def set_sort_no(self, sort_no):
        self.sort_no = sort_no

    def get_obsvtr_nm(self):
        return self.obsvtr_nm

    def set_obsvtr_nm(self, obsvtr_nm):
        self.obsvtr_nm = obsvtr_nm

    def get_obsvtr_knd(self):
        return self.obsvtr_knd

    def set_obsvtr_knd(self, obsvtr_knd):
        self.obsvtr_knd = obsvtr_knd

    def get_lat(self):
        return self.lat

    def set_lat(self, lat):
        self.lat = lat

    def get_lon(self):
        return self.lon

    def set_lon(self, lon):
        self.lon = lon

    def get_tdlv_obsvtr_id(self):
        return self.tdlv_obsvtr_id

    def set_tdlv_obsvtr_id(self, tdlv_obsvtr_id):
        self.tdlv_obsvtr_id = tdlv_obsvtr_id

    def get_predc_arcsr_obsvtr_id(self):
        return self.predc_arcsr_obsvtr_id

    def set_predc_arcsr_obsvtr_id(self, predc_arcsr_obsvtr_id):
        self.predc_arcsr_obsvtr_id = predc_arcsr_obsvtr_id

    def get_predc_wtem_obsvtr_id(self):
        return self.predc_wtem_obsvtr_id

    def set_predc_wtem_obsvtr_id(self, predc_wtem_obsvtr_id):
        self.predc_wtem_obsvtr_id = predc_wtem_obsvtr_id

    def get_wind_obsvtr_id(self):
        return self.wind_obsvtr_id

    def set_wind_obsvtr_id(self, wind_obsvtr_id):
        self.wind_obsvtr_id = wind_obsvtr_id

    def get_wv_obsvtr_id(self):
        return self.wv_obsvtr_id

    def set_wv_obsvtr_id(self, wv_obsvtr_id):
        self.wv_obsvtr_id = wv_obsvtr_id

    def get_stts_24hr(self):
        return self.stts_24hr

    def set_stts_24hr(self, stts_24hr):
        self.stts_24hr = stts_24hr

    def get_stts_48hr(self):
        return self.stts_48hr

    def set_stts_48hr(self, stts_48hr):
        self.stts_48hr = stts_48hr

    def get_threshold_se(self):
        return self.threshold_se

    def set_threshold_se(self, threshold_se):
        self.threshold_se = threshold_se

    def get_threshold_bgng(self):
        return self.threshold_bgng

    def set_threshold_bgng(self, threshold_bgng):
        self.threshold_bgng = threshold_bgng

    def get_threshold_end(self):
        return self.threshold_end

    def set_threshold_end(self, threshold_end):
        self.threshold_end = threshold_end


class ThresholdData:
    def __init__(self):
        self.arr = [False] * 48
        self.zone_no = None
        self.msfrtn_se = None
        self.oc_artcl_se = None
        self.obsvtr_id = None
        self.obsvtr_nm = None
        self.sort_no = None
        self.job_ymd = None
        self.predc_vl = [None] * 48
        self.chk = [False] * 48

    def set_check_value(self, index, value):
        self.arr[index] = value

    def check_value_length(self):
        return len(self.arr)

    def get_check_value(self, index):
        return self.arr[index]

    def get_arr(self):
        return self.arr

    def get_zone_no(self):
        return self.zone_no

    def set_zone_no(self, zone_no):
        self.zone_no = zone_no

    def get_msfrtn_se(self):
        return self.msfrtn_se

    def set_msfrtn_se(self, msfrtn_se):
        self.msfrtn_se = msfrtn_se

    def get_oc_artcl_se(self):
        return self.oc_artcl_se

    def set_oc_artcl_se(self, oc_artcl_se):
        self.oc_artcl_se = oc_artcl_se

    def get_obsvtr_id(self):
        return self.obsvtr_id

    def set_obsvtr_id(self, obsvtr_id):
        self.obsvtr_id = obsvtr_id

    def get_obsvtr_nm(self):
        return self.obsvtr_nm

    def set_obsvtr_nm(self, obsvtr_nm):
        self.obsvtr_nm = obsvtr_nm

    def get_sort_no(self):
        return self.sort_no

    def set_sort_no(self, sort_no):
        self.sort_no = sort_no

    def get_job_ymd(self):
        return self.job_ymd

    def set_job_ymd(self, job_ymd):
        self.job_ymd = job_ymd

    def get_predc_vl(self, index):
        return self.predc_vl[index]

    def set_predc_vl(self, index, value):
        self.predc_vl[index] = value

    def is_chk(self, index):
        return self.chk[index]

    def set_chk(self, index, value):
        self.chk[index] = value


def alarm_mapping_db():
    # psgl.delete_alarm()
    toi = datetime.now()  # TODO:FIXME:
    formatted_now = toi.strftime("%Y%m%d")

    file = "save/miscellaneous/output_all4land/model_timeseries_20240701_for_alarm_v6.csv"
    reader = csv.reader(file)
    is_first_line = True
    data_list = []
    grouped_data = defaultdict(list)
    # info_data = psgl.select_threshold_info()  # 임계치 기준 조회

    for line in reader:
        if is_first_line:
            is_first_line = False
            continue

        info = ThresholdInfo()
        # TODO: FIXME: 어차피 이 정보가 없으므로 아래 코드 실행할 수 없음
        # 그냥 부장님이 말한 논리대로 구현하는게 맞을듯

        thresh_data = ThresholdData()
        data = line

        # for info_item in info_data:
        #     # 정렬값이랑 csv파일에 num이랑 동일한지 에 대한 조건문 결과가 true인 경우 임계치 기준값들을 info에 설정한다.
        #     if data[1] == str(info_item.get_sort_no()):
        #         info.set_threshold_se(info_item.get_threshold_se())
        #         info.set_threshold_bgng(info_item.get_threshold_bgng())
        #         info.set_threshold_end(info_item.get_threshold_end())
        #         break

        if info.get_threshold_se() and info.get_threshold_bgng():
            begin = float(info.get_threshold_bgng())
            threshold = int(info.get_threshold_se())

            # alarm csv파일에 있는 0시부터 48시까지  의 데이터 값과 임계치 기준값을 비교하여 true/false값을  vo에 넣어준다.
            for k in range(22, 70):
                value = float(data[k])
                if threshold == 1:
                    thresh_data.set_check_value(k - 22, value >= begin)
                elif threshold == 2:
                    thresh_data.set_check_value(k - 22, value <= begin)
                elif threshold == 3:
                    end = float(info.get_threshold_end())
                    thresh_data.set_check_value(
                        k - 22, begin <= value <= end
                    )
                elif threshold == 4:
                    end = float(info.get_threshold_end())
                    thresh_data.set_check_value(
                        k - 22, value >= begin or value <= end
                    )

            thresh_data.set_zone_no(int(data[2]))
            thresh_data.set_msfrtn_se(int(data[3]))
            thresh_data.set_oc_artcl_se(int(data[6]))
            thresh_data.set_obsvtr_id(data[11])
            thresh_data.set_sort_no(int(data[1]))
            thresh_data.set_job_ymd(formatted_now)
            for i in range(22, 70):
                setattr(thresh_data, f"predc_vl_{i-22:02}", data[i])
            data_list.append(thresh_data)
        # else:
        # logger.info("임계치 정보 null")

    # if not data_list:
    #     logger.info("파싱 데이터 없음")
    #     flg_alarm_update = "N"
    # else:
    # alarm_db = psgl.insert_forecast_alarm_model_data(data_list)
    info = ThresholdInfo()
    info.set_job_ymd(formatted_now)
    # psgl.update_columns(info)

    # 모든 vo 값들을 list에 담겨져있고 list값을 groupedData(hashmap형식)에 값을 넣는다.
    for item in data_list:
        key = f"{item.get_zone_no()}-{item.get_msfrtn_se()}"
        grouped_data[key].append(item)

    for key, items in grouped_data.items():
        #  groupedData안에 value(임계치보다 큰경우 true 아닌경우
        #  false 에대한 값)값에서 0~24에서 하나라도 true인 경우는
        #  0~24시간이내 조기경보가 발생한다고 판단,
        #  Stts_24hr 에 true값 선언
        #  25~47에서 하나라도 true가 있을경우 25~48시간이내
        #  조기경보 발생한다고 판단, Stts_48hr 에 true선언
        temp24, temp48 = False, False
        for j in range(2):
            k_index = 25 if j == 1 else 1
            day = 47 if j == 1 else 24

            for k in range(k_index, day):
                chk = all(
                    any(vo.get_check_value(k + m) for m in range(-1, 2))
                    for vo in items
                )
                if chk:
                    if day == 24:
                        temp24 = True
                    else:
                        temp48 = True
                    break

        if temp24 or temp48:
            info.set_stts_24hr("Y" if temp24 else "N")
            info.set_stts_48hr("Y" if temp48 else "N")
            info.set_zone_no(items[0].get_zone_no())
            # psgl.update_threshold_data(info)


if __name__ == "__main__":
    alarm_mapping_db()
