# from ssl import Options
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
import time
from selenium.webdriver.common.by import By
def selenchik(asern,zvezda):
    debugger_address = 'localhost:2618' 
    c_options = Options() 
    c_options.add_experimental_option("debuggerAddress", debugger_address) 
    service = Service(executable_path='chromedriver.exe')
    driver =webdriver.Chrome(options=c_options)

    driver.get('https://fragment.com/stars')

    time.sleep(3)

    elem = driver.find_element(By.LINK_TEXT,"Buy Stars Package")
    elem.click()
    time.sleep(2)
    zv = driver.find_element(By.NAME,"query")
    zv.click()
    zv.send_keys(asern)
    zv = driver.find_element(By.NAME,"quantity")
    zv.click()
    zv.send_keys(zvezda)
    time.sleep(2)

#7979136112:AAGJBYdasZA55TmdzjZXvoTasAC74W9V104