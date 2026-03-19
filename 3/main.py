import time
import csv
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options


options = Options()
options.add_argument("--headless")
options.add_argument("--start-maximized")

driver = webdriver.Chrome(options=options)
base_url = "http://books.toscrape.com/"

data = []

for page in range(1, 11):
    url = base_url.format(page)
    driver.get(url)
    time.sleep(2)

    books = driver.find_elements(By.CLASS_NAME, "product_pod")
    for book in books:
        title = book.find_element(By.TAG_NAME, "h3").text
        price = book.find_element(By.CLASS_NAME, "price_color").text
        availability = book.find_element(By.CLASS_NAME, "availability").text.strip()
        rating = book.find_element(By.CLASS_NAME, "star-rating").get_attribute("class").split()[-1]
        link = book.find_element(By.TAG_NAME, "a").get_attribute("href")
        data.append([title, price, availability, rating, link])

with open("books.csv", "w", newline='', encoding="utf-8") as file:
    writer = csv.writer(file)
    writer.writerow(["Title", "Price", "Availability", "Rating", "Link"])
    writer.writerows(data)

driver.quit()