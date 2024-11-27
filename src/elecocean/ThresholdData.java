// Decompiled by Jad v1.5.8g. Copyright 2001 Pavel Kouznetsov.
// Jad home page: http://www.kpdus.com/jad.html
// Decompiler options: packimports(3) 
// Source File Name:   ThresholdData.java

package kr.go.khoa.kofdi.data.forecastAreaModel.model;


public class ThresholdData
{

    public ThresholdData()
    {
        arr = new boolean[48];
    }

    public void setCheckValue(int index, boolean value)
    {
        arr[index] = value;
    }

    public int checkValueLength()
    {
        return arr.length;
    }

    public boolean getCheckValue(int index)
    {
        return arr[index];
    }

    public boolean[] getArr()
    {
        return arr;
    }

    public Integer getZone_no()
    {
        return zone_no;
    }

    public void setZone_no(Integer zone_no)
    {
        this.zone_no = zone_no;
    }

    public Integer getMsfrtn_se()
    {
        return msfrtn_se;
    }

    public void setMsfrtn_se(Integer msfrtn_se)
    {
        this.msfrtn_se = msfrtn_se;
    }

    public Integer getOc_artcl_se()
    {
        return oc_artcl_se;
    }

    public void setOc_artcl_se(Integer oc_artcl_se)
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

    public String getObsvtr_nm()
    {
        return obsvtr_nm;
    }

    public void setObsvtr_nm(String obsvtr_nm)
    {
        this.obsvtr_nm = obsvtr_nm;
    }

    public Integer getSort_no()
    {
        return sort_no;
    }

    public void setSort_no(Integer sort_no)
    {
        this.sort_no = sort_no;
    }

    public String getJob_ymd()
    {
        return job_ymd;
    }

    public void setJob_ymd(String job_ymd)
    {
        this.job_ymd = job_ymd;
    }

    public String getPredc_vl_00()
    {
        return predc_vl_00;
    }

    public void setPredc_vl_00(String predc_vl_00)
    {
        this.predc_vl_00 = predc_vl_00;
    }

    public String getPredc_vl_01()
    {
        return predc_vl_01;
    }

    public void setPredc_vl_01(String predc_vl_01)
    {
        this.predc_vl_01 = predc_vl_01;
    }

    public String getPredc_vl_02()
    {
        return predc_vl_02;
    }

    public void setPredc_vl_02(String predc_vl_02)
    {
        this.predc_vl_02 = predc_vl_02;
    }

    public String getPredc_vl_03()
    {
        return predc_vl_03;
    }

    public void setPredc_vl_03(String predc_vl_03)
    {
        this.predc_vl_03 = predc_vl_03;
    }

    public String getPredc_vl_04()
    {
        return predc_vl_04;
    }

    public void setPredc_vl_04(String predc_vl_04)
    {
        this.predc_vl_04 = predc_vl_04;
    }

    public String getPredc_vl_05()
    {
        return predc_vl_05;
    }

    public void setPredc_vl_05(String predc_vl_05)
    {
        this.predc_vl_05 = predc_vl_05;
    }

    public String getPredc_vl_06()
    {
        return predc_vl_06;
    }

    public void setPredc_vl_06(String predc_vl_06)
    {
        this.predc_vl_06 = predc_vl_06;
    }

    public String getPredc_vl_07()
    {
        return predc_vl_07;
    }

    public void setPredc_vl_07(String predc_vl_07)
    {
        this.predc_vl_07 = predc_vl_07;
    }

    public String getPredc_vl_08()
    {
        return predc_vl_08;
    }

    public void setPredc_vl_08(String predc_vl_08)
    {
        this.predc_vl_08 = predc_vl_08;
    }

    public String getPredc_vl_09()
    {
        return predc_vl_09;
    }

    public void setPredc_vl_09(String predc_vl_09)
    {
        this.predc_vl_09 = predc_vl_09;
    }

    public String getPredc_vl_10()
    {
        return predc_vl_10;
    }

    public void setPredc_vl_10(String predc_vl_10)
    {
        this.predc_vl_10 = predc_vl_10;
    }

    public String getPredc_vl_11()
    {
        return predc_vl_11;
    }

    public void setPredc_vl_11(String predc_vl_11)
    {
        this.predc_vl_11 = predc_vl_11;
    }

    public String getPredc_vl_12()
    {
        return predc_vl_12;
    }

    public void setPredc_vl_12(String predc_vl_12)
    {
        this.predc_vl_12 = predc_vl_12;
    }

    public String getPredc_vl_13()
    {
        return predc_vl_13;
    }

    public void setPredc_vl_13(String predc_vl_13)
    {
        this.predc_vl_13 = predc_vl_13;
    }

    public String getPredc_vl_14()
    {
        return predc_vl_14;
    }

    public void setPredc_vl_14(String predc_vl_14)
    {
        this.predc_vl_14 = predc_vl_14;
    }

    public String getPredc_vl_15()
    {
        return predc_vl_15;
    }

    public void setPredc_vl_15(String predc_vl_15)
    {
        this.predc_vl_15 = predc_vl_15;
    }

    public String getPredc_vl_16()
    {
        return predc_vl_16;
    }

    public void setPredc_vl_16(String predc_vl_16)
    {
        this.predc_vl_16 = predc_vl_16;
    }

    public String getPredc_vl_17()
    {
        return predc_vl_17;
    }

    public void setPredc_vl_17(String predc_vl_17)
    {
        this.predc_vl_17 = predc_vl_17;
    }

    public String getPredc_vl_18()
    {
        return predc_vl_18;
    }

    public void setPredc_vl_18(String predc_vl_18)
    {
        this.predc_vl_18 = predc_vl_18;
    }

    public String getPredc_vl_19()
    {
        return predc_vl_19;
    }

    public void setPredc_vl_19(String predc_vl_19)
    {
        this.predc_vl_19 = predc_vl_19;
    }

    public String getPredc_vl_20()
    {
        return predc_vl_20;
    }

    public void setPredc_vl_20(String predc_vl_20)
    {
        this.predc_vl_20 = predc_vl_20;
    }

    public String getPredc_vl_21()
    {
        return predc_vl_21;
    }

    public void setPredc_vl_21(String predc_vl_21)
    {
        this.predc_vl_21 = predc_vl_21;
    }

    public String getPredc_vl_22()
    {
        return predc_vl_22;
    }

    public void setPredc_vl_22(String predc_vl_22)
    {
        this.predc_vl_22 = predc_vl_22;
    }

    public String getPredc_vl_23()
    {
        return predc_vl_23;
    }

    public void setPredc_vl_23(String predc_vl_23)
    {
        this.predc_vl_23 = predc_vl_23;
    }

    public String getPredc_vl_24()
    {
        return predc_vl_24;
    }

    public void setPredc_vl_24(String predc_vl_24)
    {
        this.predc_vl_24 = predc_vl_24;
    }

    public String getPredc_vl_25()
    {
        return predc_vl_25;
    }

    public void setPredc_vl_25(String predc_vl_25)
    {
        this.predc_vl_25 = predc_vl_25;
    }

    public String getPredc_vl_26()
    {
        return predc_vl_26;
    }

    public void setPredc_vl_26(String predc_vl_26)
    {
        this.predc_vl_26 = predc_vl_26;
    }

    public String getPredc_vl_27()
    {
        return predc_vl_27;
    }

    public void setPredc_vl_27(String predc_vl_27)
    {
        this.predc_vl_27 = predc_vl_27;
    }

    public String getPredc_vl_28()
    {
        return predc_vl_28;
    }

    public void setPredc_vl_28(String predc_vl_28)
    {
        this.predc_vl_28 = predc_vl_28;
    }

    public String getPredc_vl_29()
    {
        return predc_vl_29;
    }

    public void setPredc_vl_29(String predc_vl_29)
    {
        this.predc_vl_29 = predc_vl_29;
    }

    public String getPredc_vl_30()
    {
        return predc_vl_30;
    }

    public void setPredc_vl_30(String predc_vl_30)
    {
        this.predc_vl_30 = predc_vl_30;
    }

    public String getPredc_vl_31()
    {
        return predc_vl_31;
    }

    public void setPredc_vl_31(String predc_vl_31)
    {
        this.predc_vl_31 = predc_vl_31;
    }

    public String getPredc_vl_32()
    {
        return predc_vl_32;
    }

    public void setPredc_vl_32(String predc_vl_32)
    {
        this.predc_vl_32 = predc_vl_32;
    }

    public String getPredc_vl_33()
    {
        return predc_vl_33;
    }

    public void setPredc_vl_33(String predc_vl_33)
    {
        this.predc_vl_33 = predc_vl_33;
    }

    public String getPredc_vl_34()
    {
        return predc_vl_34;
    }

    public void setPredc_vl_34(String predc_vl_34)
    {
        this.predc_vl_34 = predc_vl_34;
    }

    public String getPredc_vl_35()
    {
        return predc_vl_35;
    }

    public void setPredc_vl_35(String predc_vl_35)
    {
        this.predc_vl_35 = predc_vl_35;
    }

    public String getPredc_vl_36()
    {
        return predc_vl_36;
    }

    public void setPredc_vl_36(String predc_vl_36)
    {
        this.predc_vl_36 = predc_vl_36;
    }

    public String getPredc_vl_37()
    {
        return predc_vl_37;
    }

    public void setPredc_vl_37(String predc_vl_37)
    {
        this.predc_vl_37 = predc_vl_37;
    }

    public String getPredc_vl_38()
    {
        return predc_vl_38;
    }

    public void setPredc_vl_38(String predc_vl_38)
    {
        this.predc_vl_38 = predc_vl_38;
    }

    public String getPredc_vl_39()
    {
        return predc_vl_39;
    }

    public void setPredc_vl_39(String predc_vl_39)
    {
        this.predc_vl_39 = predc_vl_39;
    }

    public String getPredc_vl_40()
    {
        return predc_vl_40;
    }

    public void setPredc_vl_40(String predc_vl_40)
    {
        this.predc_vl_40 = predc_vl_40;
    }

    public String getPredc_vl_41()
    {
        return predc_vl_41;
    }

    public void setPredc_vl_41(String predc_vl_41)
    {
        this.predc_vl_41 = predc_vl_41;
    }

    public String getPredc_vl_42()
    {
        return predc_vl_42;
    }

    public void setPredc_vl_42(String predc_vl_42)
    {
        this.predc_vl_42 = predc_vl_42;
    }

    public String getPredc_vl_43()
    {
        return predc_vl_43;
    }

    public void setPredc_vl_43(String predc_vl_43)
    {
        this.predc_vl_43 = predc_vl_43;
    }

    public String getPredc_vl_44()
    {
        return predc_vl_44;
    }

    public void setPredc_vl_44(String predc_vl_44)
    {
        this.predc_vl_44 = predc_vl_44;
    }

    public String getPredc_vl_45()
    {
        return predc_vl_45;
    }

    public void setPredc_vl_45(String predc_vl_45)
    {
        this.predc_vl_45 = predc_vl_45;
    }

    public String getPredc_vl_46()
    {
        return predc_vl_46;
    }

    public void setPredc_vl_46(String predc_vl_46)
    {
        this.predc_vl_46 = predc_vl_46;
    }

    public String getPredc_vl_47()
    {
        return predc_vl_47;
    }

    public void setPredc_vl_47(String predc_vl_47)
    {
        this.predc_vl_47 = predc_vl_47;
    }

    public boolean isChk_00()
    {
        return chk_00;
    }

    public void setChk_00(boolean chk_00)
    {
        this.chk_00 = chk_00;
    }

    public boolean isChk_01()
    {
        return chk_01;
    }

    public void setChk_01(boolean chk_01)
    {
        this.chk_01 = chk_01;
    }

    public boolean isChk_02()
    {
        return chk_02;
    }

    public void setChk_02(boolean chk_02)
    {
        this.chk_02 = chk_02;
    }

    public boolean isChk_03()
    {
        return chk_03;
    }

    public void setChk_03(boolean chk_03)
    {
        this.chk_03 = chk_03;
    }

    public boolean isChk_04()
    {
        return chk_04;
    }

    public void setChk_04(boolean chk_04)
    {
        this.chk_04 = chk_04;
    }

    public boolean isChk_05()
    {
        return chk_05;
    }

    public void setChk_05(boolean chk_05)
    {
        this.chk_05 = chk_05;
    }

    public boolean isChk_06()
    {
        return chk_06;
    }

    public void setChk_06(boolean chk_06)
    {
        this.chk_06 = chk_06;
    }

    public boolean isChk_07()
    {
        return chk_07;
    }

    public void setChk_07(boolean chk_07)
    {
        this.chk_07 = chk_07;
    }

    public boolean isChk_08()
    {
        return chk_08;
    }

    public void setChk_08(boolean chk_08)
    {
        this.chk_08 = chk_08;
    }

    public boolean isChk_09()
    {
        return chk_09;
    }

    public void setChk_09(boolean chk_09)
    {
        this.chk_09 = chk_09;
    }

    public boolean isChk_10()
    {
        return chk_10;
    }

    public void setChk_10(boolean chk_10)
    {
        this.chk_10 = chk_10;
    }

    public boolean isChk_11()
    {
        return chk_11;
    }

    public void setChk_11(boolean chk_11)
    {
        this.chk_11 = chk_11;
    }

    public boolean isChk_12()
    {
        return chk_12;
    }

    public void setChk_12(boolean chk_12)
    {
        this.chk_12 = chk_12;
    }

    public boolean isChk_13()
    {
        return chk_13;
    }

    public void setChk_13(boolean chk_13)
    {
        this.chk_13 = chk_13;
    }

    public boolean isChk_14()
    {
        return chk_14;
    }

    public void setChk_14(boolean chk_14)
    {
        this.chk_14 = chk_14;
    }

    public boolean isChk_15()
    {
        return chk_15;
    }

    public void setChk_15(boolean chk_15)
    {
        this.chk_15 = chk_15;
    }

    public boolean isChk_16()
    {
        return chk_16;
    }

    public void setChk_16(boolean chk_16)
    {
        this.chk_16 = chk_16;
    }

    public boolean isChk_17()
    {
        return chk_17;
    }

    public void setChk_17(boolean chk_17)
    {
        this.chk_17 = chk_17;
    }

    public boolean isChk_18()
    {
        return chk_18;
    }

    public void setChk_18(boolean chk_18)
    {
        this.chk_18 = chk_18;
    }

    public boolean isChk_19()
    {
        return chk_19;
    }

    public void setChk_19(boolean chk_19)
    {
        this.chk_19 = chk_19;
    }

    public boolean isChk_20()
    {
        return chk_20;
    }

    public void setChk_20(boolean chk_20)
    {
        this.chk_20 = chk_20;
    }

    public boolean isChk_21()
    {
        return chk_21;
    }

    public void setChk_21(boolean chk_21)
    {
        this.chk_21 = chk_21;
    }

    public boolean isChk_22()
    {
        return chk_22;
    }

    public void setChk_22(boolean chk_22)
    {
        this.chk_22 = chk_22;
    }

    public boolean isChk_23()
    {
        return chk_23;
    }

    public void setChk_23(boolean chk_23)
    {
        this.chk_23 = chk_23;
    }

    public boolean isChk_24()
    {
        return chk_24;
    }

    public void setChk_24(boolean chk_24)
    {
        this.chk_24 = chk_24;
    }

    public boolean isChk_25()
    {
        return chk_25;
    }

    public void setChk_25(boolean chk_25)
    {
        this.chk_25 = chk_25;
    }

    public boolean isChk_26()
    {
        return chk_26;
    }

    public void setChk_26(boolean chk_26)
    {
        this.chk_26 = chk_26;
    }

    public boolean isChk_27()
    {
        return chk_27;
    }

    public void setChk_27(boolean chk_27)
    {
        this.chk_27 = chk_27;
    }

    public boolean isChk_28()
    {
        return chk_28;
    }

    public void setChk_28(boolean chk_28)
    {
        this.chk_28 = chk_28;
    }

    public boolean isChk_29()
    {
        return chk_29;
    }

    public void setChk_29(boolean chk_29)
    {
        this.chk_29 = chk_29;
    }

    public boolean isChk_30()
    {
        return chk_30;
    }

    public void setChk_30(boolean chk_30)
    {
        this.chk_30 = chk_30;
    }

    public boolean isChk_31()
    {
        return chk_31;
    }

    public void setChk_31(boolean chk_31)
    {
        this.chk_31 = chk_31;
    }

    public boolean isChk_32()
    {
        return chk_32;
    }

    public void setChk_32(boolean chk_32)
    {
        this.chk_32 = chk_32;
    }

    public boolean isChk_33()
    {
        return chk_33;
    }

    public void setChk_33(boolean chk_33)
    {
        this.chk_33 = chk_33;
    }

    public boolean isChk_34()
    {
        return chk_34;
    }

    public void setChk_34(boolean chk_34)
    {
        this.chk_34 = chk_34;
    }

    public boolean isChk_35()
    {
        return chk_35;
    }

    public void setChk_35(boolean chk_35)
    {
        this.chk_35 = chk_35;
    }

    public boolean isChk_36()
    {
        return chk_36;
    }

    public void setChk_36(boolean chk_36)
    {
        this.chk_36 = chk_36;
    }

    public boolean isChk_37()
    {
        return chk_37;
    }

    public void setChk_37(boolean chk_37)
    {
        this.chk_37 = chk_37;
    }

    public boolean isChk_38()
    {
        return chk_38;
    }

    public void setChk_38(boolean chk_38)
    {
        this.chk_38 = chk_38;
    }

    public boolean isChk_39()
    {
        return chk_39;
    }

    public void setChk_39(boolean chk_39)
    {
        this.chk_39 = chk_39;
    }

    public boolean isChk_40()
    {
        return chk_40;
    }

    public void setChk_40(boolean chk_40)
    {
        this.chk_40 = chk_40;
    }

    public boolean isChk_41()
    {
        return chk_41;
    }

    public void setChk_41(boolean chk_41)
    {
        this.chk_41 = chk_41;
    }

    public boolean isChk_42()
    {
        return chk_42;
    }

    public void setChk_42(boolean chk_42)
    {
        this.chk_42 = chk_42;
    }

    public boolean isChk_43()
    {
        return chk_43;
    }

    public void setChk_43(boolean chk_43)
    {
        this.chk_43 = chk_43;
    }

    public boolean isChk_44()
    {
        return chk_44;
    }

    public void setChk_44(boolean chk_44)
    {
        this.chk_44 = chk_44;
    }

    public boolean isChk_45()
    {
        return chk_45;
    }

    public void setChk_45(boolean chk_45)
    {
        this.chk_45 = chk_45;
    }

    public boolean isChk_46()
    {
        return chk_46;
    }

    public void setChk_46(boolean chk_46)
    {
        this.chk_46 = chk_46;
    }

    public boolean isChk_47()
    {
        return chk_47;
    }

    public void setChk_47(boolean chk_47)
    {
        this.chk_47 = chk_47;
    }

    private Integer zone_no;
    private Integer msfrtn_se;
    private Integer oc_artcl_se;
    private String obsvtr_id;
    private String obsvtr_nm;
    private Integer sort_no;
    private String job_ymd;
    private boolean arr[];
    private String predc_vl_00;
    private String predc_vl_01;
    private String predc_vl_02;
    private String predc_vl_03;
    private String predc_vl_04;
    private String predc_vl_05;
    private String predc_vl_06;
    private String predc_vl_07;
    private String predc_vl_08;
    private String predc_vl_09;
    private String predc_vl_10;
    private String predc_vl_11;
    private String predc_vl_12;
    private String predc_vl_13;
    private String predc_vl_14;
    private String predc_vl_15;
    private String predc_vl_16;
    private String predc_vl_17;
    private String predc_vl_18;
    private String predc_vl_19;
    private String predc_vl_20;
    private String predc_vl_21;
    private String predc_vl_22;
    private String predc_vl_23;
    private String predc_vl_24;
    private String predc_vl_25;
    private String predc_vl_26;
    private String predc_vl_27;
    private String predc_vl_28;
    private String predc_vl_29;
    private String predc_vl_30;
    private String predc_vl_31;
    private String predc_vl_32;
    private String predc_vl_33;
    private String predc_vl_34;
    private String predc_vl_35;
    private String predc_vl_36;
    private String predc_vl_37;
    private String predc_vl_38;
    private String predc_vl_39;
    private String predc_vl_40;
    private String predc_vl_41;
    private String predc_vl_42;
    private String predc_vl_43;
    private String predc_vl_44;
    private String predc_vl_45;
    private String predc_vl_46;
    private String predc_vl_47;
    private boolean chk_00;
    private boolean chk_01;
    private boolean chk_02;
    private boolean chk_03;
    private boolean chk_04;
    private boolean chk_05;
    private boolean chk_06;
    private boolean chk_07;
    private boolean chk_08;
    private boolean chk_09;
    private boolean chk_10;
    private boolean chk_11;
    private boolean chk_12;
    private boolean chk_13;
    private boolean chk_14;
    private boolean chk_15;
    private boolean chk_16;
    private boolean chk_17;
    private boolean chk_18;
    private boolean chk_19;
    private boolean chk_20;
    private boolean chk_21;
    private boolean chk_22;
    private boolean chk_23;
    private boolean chk_24;
    private boolean chk_25;
    private boolean chk_26;
    private boolean chk_27;
    private boolean chk_28;
    private boolean chk_29;
    private boolean chk_30;
    private boolean chk_31;
    private boolean chk_32;
    private boolean chk_33;
    private boolean chk_34;
    private boolean chk_35;
    private boolean chk_36;
    private boolean chk_37;
    private boolean chk_38;
    private boolean chk_39;
    private boolean chk_40;
    private boolean chk_41;
    private boolean chk_42;
    private boolean chk_43;
    private boolean chk_44;
    private boolean chk_45;
    private boolean chk_46;
    private boolean chk_47;
}
