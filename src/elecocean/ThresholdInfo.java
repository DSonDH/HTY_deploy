// Decompiled by Jad v1.5.8g. Copyright 2001 Pavel Kouznetsov.
// Jad home page: http://www.kpdus.com/jad.html
// Decompiler options: packimports(3) 
// Source File Name:   ThresholdInfo.java

package kr.go.khoa.kofdi.data.forecastAreaModel.model;


public class ThresholdInfo
{

    public ThresholdInfo()
    {
    }

    public String getJob_ymd()
    {
        return job_ymd;
    }

    public void setJob_ymd(String job_ymd)
    {
        this.job_ymd = job_ymd;
    }

    public Integer getZone_no()
    {
        return zone_no;
    }

    public void setZone_no(Integer zone_no)
    {
        this.zone_no = zone_no;
    }

    public String getZone_nm()
    {
        return zone_nm;
    }

    public void setZone_nm(String zone_nm)
    {
        this.zone_nm = zone_nm;
    }

    public String getMsfrtn_se()
    {
        return msfrtn_se;
    }

    public void setMsfrtn_se(String msfrtn_se)
    {
        this.msfrtn_se = msfrtn_se;
    }

    public String getOc_artcl_se()
    {
        return oc_artcl_se;
    }

    public void setOc_artcl_se(String oc_artcl_se)
    {
        this.oc_artcl_se = oc_artcl_se;
    }

    public String getObsvtr_id()
    {
        return obsvtr_id;
    }

    public void setObsvtr_id(String obsvtr_id)
    {
        this.obsvtr_id = obsvtr_id;
    }

    public Integer getSort_no()
    {
        return sort_no;
    }

    public void setSort_no(Integer sort_no)
    {
        this.sort_no = sort_no;
    }

    public String getObsvtr_nm()
    {
        return obsvtr_nm;
    }

    public void setObsvtr_nm(String obsvtr_nm)
    {
        this.obsvtr_nm = obsvtr_nm;
    }

    public String getObsvtr_knd()
    {
        return obsvtr_knd;
    }

    public void setObsvtr_knd(String obsvtr_knd)
    {
        this.obsvtr_knd = obsvtr_knd;
    }

    public String getLat()
    {
        return lat;
    }

    public void setLat(String lat)
    {
        this.lat = lat;
    }

    public String getLon()
    {
        return lon;
    }

    public void setLon(String lon)
    {
        this.lon = lon;
    }

    public String getTdlv_obsvtr_id()
    {
        return tdlv_obsvtr_id;
    }

    public void setTdlv_obsvtr_id(String tdlv_obsvtr_id)
    {
        this.tdlv_obsvtr_id = tdlv_obsvtr_id;
    }

    public String getPredc_arcsr_obsvtr_id()
    {
        return predc_arcsr_obsvtr_id;
    }

    public void setPredc_arcsr_obsvtr_id(String predc_arcsr_obsvtr_id)
    {
        this.predc_arcsr_obsvtr_id = predc_arcsr_obsvtr_id;
    }

    public String getPredc_wtem_obsvtr_id()
    {
        return predc_wtem_obsvtr_id;
    }

    public void setPredc_wtem_obsvtr_id(String predc_wtem_obsvtr_id)
    {
        this.predc_wtem_obsvtr_id = predc_wtem_obsvtr_id;
    }

    public String getWind_obsvtr_id()
    {
        return wind_obsvtr_id;
    }

    public void setWind_obsvtr_id(String wind_obsvtr_id)
    {
        this.wind_obsvtr_id = wind_obsvtr_id;
    }

    public String getWv_obsvtr_id()
    {
        return wv_obsvtr_id;
    }

    public void setWv_obsvtr_id(String wv_obsvtr_id)
    {
        this.wv_obsvtr_id = wv_obsvtr_id;
    }

    public String getStts_24hr()
    {
        return stts_24hr;
    }

    public void setStts_24hr(String stts_24hr)
    {
        this.stts_24hr = stts_24hr;
    }

    public String getStts_48hr()
    {
        return stts_48hr;
    }

    public void setStts_48hr(String stts_48hr)
    {
        this.stts_48hr = stts_48hr;
    }

    public String getThreshold_se()
    {
        return threshold_se;
    }

    public void setThreshold_se(String threshold_se)
    {
        this.threshold_se = threshold_se;
    }

    public String getThreshold_bgng()
    {
        return threshold_bgng;
    }

    public void setThreshold_bgng(String threshold_bgng)
    {
        this.threshold_bgng = threshold_bgng;
    }

    public String getThreshold_end()
    {
        return threshold_end;
    }

    public void setThreshold_end(String threshold_end)
    {
        this.threshold_end = threshold_end;
    }

    private Integer zone_no;
    private String zone_nm;
    private String msfrtn_se;
    private String oc_artcl_se;
    private String obsvtr_id;
    private Integer sort_no;
    private String obsvtr_nm;
    private String obsvtr_knd;
    private String lat;
    private String lon;
    private String tdlv_obsvtr_id;
    private String predc_arcsr_obsvtr_id;
    private String predc_wtem_obsvtr_id;
    private String wind_obsvtr_id;
    private String wv_obsvtr_id;
    private String stts_24hr;
    private String stts_48hr;
    private String threshold_se;
    private String threshold_bgng;
    private String threshold_end;
    private String job_ymd;
}
