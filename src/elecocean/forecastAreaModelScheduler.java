package kr.go.khoa.kofdi.data.forecastAreaModel.scheduler;

import java.io.BufferedInputStream;
import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.net.URL;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardCopyOption;
import java.text.SimpleDateFormat;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Date;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import kr.go.khoa.kofdi.data.forecastAreaModel.model.IewJobLog;
import kr.go.khoa.kofdi.data.forecastAreaModel.model.ThresholdData;
import kr.go.khoa.kofdi.data.forecastAreaModel.model.ThresholdInfo;
import kr.go.khoa.kofdi.mapper.forecastAreaModelMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

@Service("forecastAreaModelScheduler")
public class forecastAreaModelScheduler {
   private static final Logger logger = LoggerFactory.getLogger(forecastAreaModelScheduler.class);
   @Value("#{systemConf['area.model.mohid.nc.path']}")
   private String mohidPath;
   @Value("#{systemConf['area.model.wrf.nc.path']}")
   private String wrfPath;
   @Value("#{systemConf['area.model.swan.nc.path']}")
   private String swanPath;
   @Value("#{systemConf['area.model.ncmohid.path']}")
   private String ncMohidPath;
   @Value("#{systemConf['area.model.ncswan.path']}")
   private String ncSwanPath;
   @Value("#{systemConf['area.model.ncwrf.path']}")
   private String ncWrfPath;
   @Value("#{systemConf['area.model.file.path']}")
   private String filePath;
   @Value("#{systemConf['area.model.console.path']}")
   private String consolePath;
   @Value("#{systemConf['area.model.alarm.path']}")
   private String alarmPath;
   @Value("#{systemConf['area.model.area.path']}")
   private String areaPath;
   @Value("#{systemConf['area.model.moveFolder.path']}")
   private String moveFolder;
   @Value("#{systemConf['area.model.delete.path']}")
   private String deletePath;
   @Value("#{systemConf['area.model.nc.path']}")
   private String testPath;
   private int alarmDB = -1;
   private int areaDB = -1;
   private String exceptionMsg = null;
   private String flg_alarm_file = "N";
   private String flg_area_file = "N";
   private String flg_alarm_update = "N";
   private String flg_area_update = "N";
   private String msg_exception = "";
   @Autowired
   private forecastAreaModelMapper psgl;

   // public void getForecastAreaModelData() throws Exception {
   //    logger.info("GET_FORECAST_AREA_MODEL_DATA...START");

   //    try {
   //       IewJobLog vo = new IewJobLog();
   //       long start = System.currentTimeMillis();
   //       LocalDateTime date = LocalDateTime.now();
   //       DateTimeFormatter jobFormatter = DateTimeFormatter.ofPattern("yyyyMMdd");
   //       DateTimeFormatter startJobFormatter = DateTimeFormatter.ofPattern("yyyyMMdd HH:mm");
   //       downloadNcFiles(ncMohidPath, mohidPath, "mohid");
   //       downloadNcFiles(ncSwanPath, swanPath, "swan");
   //       downloadNcFiles(ncWrfPath, wrfPath, "wrf");
   //       if (consoleCommand()) {
   //          alarmMappingDB();
   //          if (flg_alarm_update.equals("Y")) {
   //             areaMappingDB();
   //          }

   //          Thread.sleep(5000L);

   //          moveFile(alarmPath, moveFolder);
   //          moveFile(areaPath, moveFolder);
   //          deleteNcFiles(mohidPath);
   //          deleteNcFiles(wrfPath);
   //          deleteNcFiles(swanPath);
   //       }

   //       vo.setJob_ymd(date.format(jobFormatter));
   //       vo.setStart_job_dt(date.format(startJobFormatter));
   //       vo.setFlg_alarm_file(flg_alarm_file);
   //       vo.setFlg_area_file(flg_area_file);
   //       vo.setFlg_alarm_update(flg_alarm_update);
   //       vo.setFlg_area_update(flg_area_update);
   //       vo.setMsg_exception(msg_exception);
   //       psgl.insertJobLog(vo);
   //       long end = System.currentTimeMillis();
   //       logger.info("GET_FORECAST_AREA_MODEL_DATA TIME : " + (double)(end - start) / 1000.0D + "s");
   //    } catch (Exception e) {
   //       logger.error("Exception in getForecastAreaModelData: " + e.getMessage(), e);
   //    }

   //    logger.info("GET_FORECAST_AREA_MODEL_DATA...END");
   // }

   private void downloadNcFiles(String fileURL, String filePath, String type){
      try {
         LocalDateTime date = LocalDateTime.now().minusDays(1L);
         DateTimeFormatter formatter = DateTimeFormatter.ofPattern("yyyyMMdd");
         String strday = date.format(formatter);
         if (type.equals("mohid")) {
            fileURL = fileURL.concat("/Mohid2k_" + strday + "12.nc");
         } else if (type.equals("swan")) {
            fileURL = fileURL.concat("/L4_WA_" + strday + "12.nc");
         } else if (type.equals("wrf")) {
            fileURL = fileURL.concat("/wrfout_d02_" + strday + "06.nc");
         }

         File file = new File(filePath);
         File parentDir = file.getParentFile();
         if (!parentDir.exists()) {
            parentDir.mkdirs();
         }
         BufferedInputStream in = new BufferedInputStream((new URL(fileURL)).openStream());

         FileOutputStream fileOutputStream = new FileOutputStream(filePath);

         byte[] dataBuffer = new byte[8192];

         while(true) {
             int bytesRead;
             if ((bytesRead = in.read(dataBuffer, 0, dataBuffer.length)) == -1) {
                logger.info(filePath + " Download completed");
                break;
             }
             fileOutputStream.write(dataBuffer, 0, bytesRead);
          }
	      if (fileOutputStream != null) {
	         fileOutputStream.close();
	      }
         
	      if (in != null) {
	    	  in.close();
	      }
      } catch (IOException e) {
         logger.error("GET_SEA_OBS_DATA ERROR", e);
         e.printStackTrace();
      }

   }

   private boolean consoleCommand() {
      try {
         //ProcessBuilder processBuilder = new ProcessBuilder(new String[]{"docker", "exec", "ee53627bled", "python3", consolePath});
         ProcessBuilder processBuilder = new ProcessBuilder(new String[]{"docker", "exec", "early_warning", "python3", consolePath});
         if (processBuilder == null) {
            System.out.println("null");
         }

         Process process = processBuilder.start();
         InputStream inputStream = process.getInputStream();
         InputStreamReader inputStreamReader = new InputStreamReader(inputStream);
         new BufferedReader(inputStreamReader);
         boolean isCompleted  = process.waitFor(180L, TimeUnit.SECONDS);
         int chkPython = process.exitValue();
         if(isCompleted && chkPython == 0) {
        	 System.out.println("종료 코드: " + isCompleted);
        	 return true;
         }else {
        	 logger.error("GET_SEA_OBS_DATA ERROR", "파이선 작업 중 문제 발생");
        	 return false;
         }
      } catch (InterruptedException | IOException e) {
         e.printStackTrace();
         exceptionMsg = e.getMessage();
         msg_exception = (msg_exception == null ? "" : msg_exception + " ") + e.getMessage();
         logger.error("GET_SEA_OBS_DATA ERROR", exceptionMsg);
         return false;
      }
   }

   private static void moveFile(String sourceFilePath, String destinationFolder) {
      try {
         Path sourcePath = Paths.get(sourceFilePath);
         Path destinationPath = Paths.get(destinationFolder);
         if (!Files.exists(destinationPath, new LinkOption[0])) {
            Files.createDirectories(destinationPath);
         }

         if (Files.exists(sourcePath, new LinkOption[0])) {
            String date = (new SimpleDateFormat("yyyyMMdd")).format(new Date());
            String newFileName = sourcePath.getFileName().toString().replace(".csv", "_" + date + ".csv");
            Path newDestinationPath = destinationPath.resolve(newFileName);
            Files.move(sourcePath, newDestinationPath, StandardCopyOption.REPLACE_EXISTING);
            System.out.println("파일 이동 성공: " + newDestinationPath);
         } else {
            System.out.println("파일이 존재하지 않습니다: " + sourceFilePath);
         }
      } catch (Exception var7) {
         var7.printStackTrace();
         System.out.println("파일 이동 실패: " + sourceFilePath);
      }

   }

   private void deleteNcFiles(String filePath) {
      File file = new File(filePath);
      if (file.exists()) {
         boolean isDeleted = file.delete();
         if (isDeleted) {
            System.out.println("파일이 삭제되었습니다.");
         } else {
            System.out.println("파일 삭제에 실패했습니다.");
         }
      } else {
         System.out.println("파일이 존재하지 않습니다.");
      }

   }

   //////// TODO:FIXME:여기서 부터 보시면 됩니다.
   private void alarmMappingDB() {
      psgl.deleteAlarm();
      LocalDate now = LocalDate.now();
      DateTimeFormatter formatter = DateTimeFormatter.ofPattern("yyyyMMdd");
      String formatedNow = now.format(formatter);
      File alarmFile = new File(alarmPath);
      if (!alarmFile.exists()) {
         logger.info("Alarm file does not exist: " + alarmPath);
         flg_alarm_file = "N";
      } else {
         flg_alarm_file = "Y";

         try {
               BufferedReader reader = new BufferedReader(new InputStreamReader(new FileInputStream(alarmFile), "EUC-KR"));
                  boolean isFirstLine = true;
                  List<ThresholdData> list = new ArrayList();
                  int i = 0;
                  Map<String, List<ThresholdData>> groupedData = new LinkedHashMap();
                  List<ThresholdInfo> infoData = psgl.selectthresholdInfo(); // 임계치 기준 조회

                  while(true) {
                     String line;
                     ThresholdInfo info;
                     int index;
                     while((line = reader.readLine()) != null) {
                        if (isFirstLine) {
                           isFirstLine = false;
                        } else {
                           info = new ThresholdInfo();
                           ThresholdData vo = new ThresholdData();
                           String[] data = line.split(",");

                           for(index = 0; index < infoData.size(); ++index) {
                              //정렬값이랑 csv파일에 num이랑 동일한지 에 대한 조건문 결과가 true인 경우 임계치 기준값들을 info에 설정한다.
                              if (data[1].equals(((ThresholdInfo)infoData.get(index)).getSort_no().toString())) { 
                                 info.setThreshold_se(((ThresholdInfo)infoData.get(index)).getThreshold_se());
                                 info.setThreshold_bgng(((ThresholdInfo)infoData.get(index)).getThreshold_bgng());
                                 info.setThreshold_end(((ThresholdInfo)infoData.get(index)).getThreshold_end());
                                 break;
                              }
                           }

                           if (info.getThreshold_se() != null && info.getThreshold_bgng() != null) {
                              float begin = Float.parseFloat(info.getThreshold_bgng());
                              Integer threshold = Integer.parseInt(info.getThreshold_se());

                              // alarm csv파일에 있는 0시부터 48시까지  의 데이터 값과 임계치 기준값을 비교하여 true/false값을  vo에 넣어준다. 
                              for(int k = 22; k < 70; ++k) {
                                 if (threshold == 1) {
                                    vo.setCheckValue(k - 22, Float.parseFloat(data[k]) >= begin);
                                 } else if (threshold == 2) {
                                    vo.setCheckValue(k - 22, Float.parseFloat(data[k]) <= begin);
                                 } else {
                                    float end;
                                    if (threshold == 3) {
                                       end = Float.parseFloat(info.getThreshold_end());
                                       vo.setCheckValue(k - 22, Float.parseFloat(data[k]) >= begin && Float.parseFloat(data[k]) <= end);
                                    } else if (threshold == 4) {
                                       end = Float.parseFloat(info.getThreshold_end());
                                       vo.setCheckValue(k - 22, Float.parseFloat(data[k]) >= begin || Float.parseFloat(data[k]) <= end);
                                    }
                                 }
                              }

                              vo.setZone_no(Integer.parseInt(data[2]));
                              vo.setMsfrtn_se(Integer.parseInt(data[3]));
                              vo.setOc_artcl_se(Integer.parseInt(data[6]));
                              vo.setObsvtr_id(data[11]);
                              vo.setSort_no(Integer.parseInt(data[1]));
                              vo.setJob_ymd(formatedNow);
                              vo.setPredc_vl_00(data[22]);
                              vo.setPredc_vl_01(data[23]);
                              vo.setPredc_vl_02(data[24]);
                              vo.setPredc_vl_03(data[25]);
                              vo.setPredc_vl_04(data[26]);
                              vo.setPredc_vl_05(data[27]);
                              vo.setPredc_vl_06(data[28]);
                              vo.setPredc_vl_07(data[29]);
                              vo.setPredc_vl_08(data[30]);
                              vo.setPredc_vl_09(data[31]);
                              vo.setPredc_vl_10(data[32]);
                              vo.setPredc_vl_11(data[33]);
                              vo.setPredc_vl_12(data[34]);
                              vo.setPredc_vl_13(data[35]);
                              vo.setPredc_vl_14(data[36]);
                              vo.setPredc_vl_15(data[37]);
                              vo.setPredc_vl_16(data[38]);
                              vo.setPredc_vl_17(data[39]);
                              vo.setPredc_vl_18(data[40]);
                              vo.setPredc_vl_19(data[41]);
                              vo.setPredc_vl_20(data[42]);
                              vo.setPredc_vl_21(data[43]);
                              vo.setPredc_vl_22(data[44]);
                              vo.setPredc_vl_23(data[45]);
                              vo.setPredc_vl_24(data[46]);
                              vo.setPredc_vl_25(data[47]);
                              vo.setPredc_vl_26(data[48]);
                              vo.setPredc_vl_27(data[49]);
                              vo.setPredc_vl_28(data[50]);
                              vo.setPredc_vl_29(data[51]);
                              vo.setPredc_vl_30(data[52]);
                              vo.setPredc_vl_31(data[53]);
                              vo.setPredc_vl_32(data[54]);
                              vo.setPredc_vl_33(data[55]);
                              vo.setPredc_vl_34(data[56]);
                              vo.setPredc_vl_35(data[57]);
                              vo.setPredc_vl_36(data[58]);
                              vo.setPredc_vl_37(data[59]);
                              vo.setPredc_vl_38(data[60]);
                              vo.setPredc_vl_39(data[61]);
                              vo.setPredc_vl_40(data[62]);
                              vo.setPredc_vl_41(data[63]);
                              vo.setPredc_vl_42(data[64]);
                              vo.setPredc_vl_43(data[65]);
                              vo.setPredc_vl_44(data[66]);
                              vo.setPredc_vl_45(data[67]);
                              vo.setPredc_vl_46(data[68]);
                              vo.setPredc_vl_47(data[69]);
                              list.add(vo);
                              ++i;
                           } else {
                              logger.info("임계치 정보 null");
                           }
                        }
                     }

                     if (list.size() == 0) {
                        logger.info("파싱 데이터 없음");
                        flg_alarm_update = "N";
                     } else {
                        alarmDB = psgl.insertForecastalarmModelData(list);
                        info = new ThresholdInfo();
                        info.setJob_ymd(formatedNow);
                        psgl.updateColumns(info);
                        ArrayList<String> keyArray = new ArrayList();
                        int temp = 0;

                        //모든 vo 값들을 list에 담겨져있고 list값을 groupedData(hashmap형식)에 값을 넣는다.
                        for(Iterator var51 = list.iterator(); var51.hasNext(); ++temp) { 
                           ThresholdData item = (ThresholdData)var51.next();
                           String key = item.getZone_no() + "-" + item.getMsfrtn_se();
                           if (!groupedData.containsKey(key)) {
                              groupedData.put(key, new ArrayList());
                              keyArray.add(key);
                           }

                           ((List)groupedData.get(key)).add(item);
                        }

                        for(index = 0; index < groupedData.size(); ++index) {
                        	// groupedData안에 value(임계치보다 큰경우 true 아닌경우 
                           // false 에대한 값)값에서 0~24에서 하나라도 true인 경우는
                           // 0~24시간이내 조기경보가 발생한다고 판단, 
                           // Stts_24hr 에 true값 선언
                        	// 25~47에서 하나라도 true가 있을경우 25~48시간이내 
                           // 조기경보 발생한다고 판단, Stts_48hr 에 true선언
                           int day = 24;
                           int kIndex = 1;
                           boolean temp24 = false;
                           boolean temp48 = false;

                           for(int j = 0; j < 2; ++j) {
                              if (j == 1) {
                                 kIndex = 25;
                                 day = 47;
                              }

                              for(int k = kIndex; k < day; ++k) {
                                 boolean chk = false;

                                 for(Iterator var26 = ((List)groupedData.get(keyArray.get(index))).iterator(); var26.hasNext(); chk = true) {
                                    ThresholdData vo = (ThresholdData)var26.next();
                                    boolean tempChk = false;

                                    for(int m = -1; m < 2; ++m) {
                                       if (vo.getCheckValue(k + m)) {
                                          tempChk = true;
                                       }
                                    }

                                    if (!tempChk) {
                                       chk = false;
                                       break;
                                    }
                                 }

                                 if (chk) {
                                    if (day == 24) {
                                       temp24 = true;
                                    } else if (day == 47) {
                                       temp48 = true;
                                    }
                                    break;
                                 }
                              }
                           }

                           if (temp24 || temp48) {
                              info.setStts_24hr(temp24 ? "Y" : "N");
                              info.setStts_48hr(temp48 ? "Y" : "N");
                              info.setZone_no(((ThresholdData)((List)groupedData.get(keyArray.get(index))).get(0)).getZone_no());
                              psgl.updateThresholdData(info);
                           }
                        }
                        flg_alarm_update = "Y";
                     }

                     
                     break;
                  }
                  if (reader != null) {
                     reader.close();
                  }
         } catch (IOException e) {
            e.printStackTrace();
            exceptionMsg = e.getMessage();
            msg_exception = (msg_exception == null ? "" : msg_exception + " ") + e.getMessage();
            logger.error("GET_SEA_OBS_DATA ERROR", exceptionMsg);
         } catch (NumberFormatException e) {
            e.printStackTrace();
            exceptionMsg = e.getMessage();
            msg_exception = (msg_exception == null ? "" : msg_exception + " ") + e.getMessage();
            logger.error("GET_SEA_OBS_DATA ERROR", exceptionMsg);
         } catch (ArrayIndexOutOfBoundsException e) {
            e.printStackTrace();
            exceptionMsg = e.getMessage();
            msg_exception = (msg_exception == null ? "" : msg_exception + " ") + e.getMessage();
            logger.error("GET_SEA_OBS_DATA ERROR", exceptionMsg);
         } catch (Exception e) {
            e.printStackTrace();
            exceptionMsg = e.getMessage();
            msg_exception = (msg_exception == null ? "" : msg_exception + " ") + e.getMessage();
            logger.error("GET_SEA_OBS_DATA ERROR", exceptionMsg);
         }

      }
   }

   private void areaMappingDB() {
      psgl.deleteArea();
      LocalDate now = LocalDate.now();
      DateTimeFormatter formatter = DateTimeFormatter.ofPattern("yyyyMMdd");
      String formatedNow = now.format(formatter);

      try {
            BufferedReader reader = new BufferedReader(new InputStreamReader(new FileInputStream(areaPath), "EUC-KR"));
               boolean isFirstLine = true;
               List<ThresholdData> list = new ArrayList();
               File areaFile = new File(areaPath);
               if (areaFile.exists()) {
                  flg_area_file = "Y";
               }

               String line;
               while((line = reader.readLine()) != null) {
                  if (isFirstLine) {
                     isFirstLine = false;
                  } else {
                     ThresholdData vo = new ThresholdData();
                     String[] data = line.split(",");
                     vo.setZone_no(Integer.parseInt(data[1]));
                     vo.setObsvtr_id(data[2]);
                     vo.setOc_artcl_se(Integer.parseInt(data[4]));
                     vo.setObsvtr_nm(data[3]);
                     vo.setJob_ymd(formatedNow);
                     vo.setPredc_vl_00(data[6]);
                     vo.setPredc_vl_01(data[7]);
                     vo.setPredc_vl_02(data[8]);
                     vo.setPredc_vl_03(data[9]);
                     vo.setPredc_vl_04(data[10]);
                     vo.setPredc_vl_05(data[11]);
                     vo.setPredc_vl_06(data[12]);
                     vo.setPredc_vl_07(data[13]);
                     vo.setPredc_vl_08(data[14]);
                     vo.setPredc_vl_09(data[15]);
                     vo.setPredc_vl_10(data[16]);
                     vo.setPredc_vl_11(data[17]);
                     vo.setPredc_vl_12(data[18]);
                     vo.setPredc_vl_13(data[19]);
                     vo.setPredc_vl_14(data[20]);
                     vo.setPredc_vl_15(data[21]);
                     vo.setPredc_vl_16(data[22]);
                     vo.setPredc_vl_17(data[23]);
                     vo.setPredc_vl_18(data[24]);
                     vo.setPredc_vl_19(data[25]);
                     vo.setPredc_vl_20(data[26]);
                     vo.setPredc_vl_21(data[27]);
                     vo.setPredc_vl_22(data[28]);
                     vo.setPredc_vl_23(data[29]);
                     vo.setPredc_vl_24(data[30]);
                     vo.setPredc_vl_25(data[31]);
                     vo.setPredc_vl_26(data[32]);
                     vo.setPredc_vl_27(data[33]);
                     vo.setPredc_vl_28(data[34]);
                     vo.setPredc_vl_29(data[35]);
                     vo.setPredc_vl_30(data[36]);
                     vo.setPredc_vl_31(data[37]);
                     vo.setPredc_vl_32(data[38]);
                     vo.setPredc_vl_33(data[39]);
                     vo.setPredc_vl_34(data[40]);
                     vo.setPredc_vl_35(data[41]);
                     vo.setPredc_vl_36(data[42]);
                     vo.setPredc_vl_37(data[43]);
                     vo.setPredc_vl_38(data[44]);
                     vo.setPredc_vl_39(data[45]);
                     vo.setPredc_vl_40(data[46]);
                     vo.setPredc_vl_41(data[47]);
                     vo.setPredc_vl_42(data[48]);
                     vo.setPredc_vl_43(data[49]);
                     vo.setPredc_vl_44(data[50]);
                     vo.setPredc_vl_45(data[51]);
                     vo.setPredc_vl_46(data[52]);
                     vo.setPredc_vl_47(data[53]);
                     list.add(vo);
                  }
               }

               areaDB = psgl.insertForecastareaModelData(list);
               flg_area_update = "Y";
            
               if (reader != null) {
                  reader.close();
               }
      } catch (IOException e) {
         e.printStackTrace();
         exceptionMsg = e.getMessage();
         msg_exception = (msg_exception == null ? "" : msg_exception + " ") + e.getMessage();
         logger.error("GET_SEA_OBS_DATA ERROR", exceptionMsg);
      } catch (NumberFormatException e) {
         e.printStackTrace();
         exceptionMsg = e.getMessage();
         msg_exception = (msg_exception == null ? "" : msg_exception + " ") + e.getMessage();
         logger.error("GET_SEA_OBS_DATA ERROR", exceptionMsg);
      } catch (ArrayIndexOutOfBoundsException e) {
         e.printStackTrace();
         exceptionMsg = e.getMessage();
         msg_exception = (msg_exception == null ? "" : msg_exception + " ") + e.getMessage();
         logger.error("GET_SEA_OBS_DATA ERROR", exceptionMsg);
      } catch (Exception e) {
         e.printStackTrace();
         exceptionMsg = e.getMessage();
         msg_exception = (msg_exception == null ? "" : msg_exception + " ") + e.getMessage();
         logger.error("GET_SEA_OBS_DATA ERROR", exceptionMsg);
      }

   }
}