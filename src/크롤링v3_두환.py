from selenium import webdriver
from selenium.webdriver.common.by import By

# from selenium.webdriver.chrome.options import Options
from selenium.webdriver.edge.options import Options
from selenium.webdriver.support.ui import Select
import time

# 설정
download_dir = "data/crawling"
user_id = "ustlsh"
user_pw = "ust8898865!"

"""
다운로드 권한설정이 안되는 경우 2가지 방법
1. chrome: selenium을 사용하면 프로필 지정이 안 돼서 코드에서 크롬 프로필 불러오도록 
-> 로컬 경로로 설정 -> 다운로드 권한 열어놓음

2. edge: 권한문제는 없는것으로 보임

크롬으로 설정해서 권한 건드리던지, edge브라우저로 작동하던지.
"""

# 옵션 설정
browser_options = Options()
browser_options.add_experimental_option(
    "prefs",
    {
        "download.default_directory": download_dir,
        "download.directory_upgrade": True,
        "download.prompt_for_download": False,  # 다운로드 시 팝업 비활성화
        "safebrowsing.enabled": True,
        "safebrowsing.disable_download_protection": True,  # << 이 옵션으로 다운로드 차단 해제 가능
        "profile.default_content_setting_values.automatic_downloads": 1,  # 자동 다운로드 허용
    },
)

# driver = webdriver.Chrome(options=browser_options)
driver = webdriver.Edge(options=browser_options)

try:
    # 로그인
    driver.get("http://www.khoa.go.kr/oceangrid/cmm/login.do")
    time.sleep(2)

    driver.find_element(By.ID, "user_id").send_keys(user_id)
    driver.find_element(By.ID, "user_passwd").send_keys(user_pw)
    driver.find_element(By.ID, "btn_login").click()
    time.sleep(2)

    # 자료 페이지 이동
    driver.get("http://www.khoa.go.kr/oceangrid/gis/category/reference/distribution.do")
    time.sleep(2)

    # 설정 선택
    driver.find_element(By.ID, "radioDivSearch").click()
    time.sleep(1)
    driver.find_element(By.ID, "yearTerm").click()
    time.sleep(1)
    Select(driver.find_element(By.ID, "observerType")).select_by_value("DT")
    time.sleep(1)
    Select(driver.find_element(By.ID, "obsStation")).select_by_visible_text("인천")
    time.sleep(1)
    # Select(driver.find_element(By.ID, "observeYear")).select_by_value("2013")
    # time.sleep(1)

    # 검색
    driver.find_element(By.XPATH, "//a[contains(@onclick, 'fn_search')]").click()
    time.sleep(3)

    # 1~3 페이지 반복 다운로드
    for page in [1, 2]:
        print(f"[{page}페이지] 전체 선택 및 다운로드...")

        # checkboxes = driver.find_elements(By.CLASS_NAME, "filedownList")
        # for checkbox in checkboxes:
        #     driver.execute_script("arguments[0].click();", checkbox)
        driver.find_element(By.ID, "checkboxAll").click()
        time.sleep(1)

        # download_button = driver.find_element(By.NAME, "zipdown")
        # driver.execute_script("arguments[0].click();", download_button)
        driver.find_element(By.XPATH, '//*[@id="rightContentDIV"]/p[2]/input').click()
        time.sleep(6)

        if page < 3:
            driver.execute_script(f"goPage({page+1});")
            time.sleep(3)

finally:
    driver.quit()
    print("✅ 모든 다운로드 완료 및 브라우저 종료")
