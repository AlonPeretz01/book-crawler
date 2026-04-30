import time
import math
import re
import pandas as pd
import json
import os
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager

BASE_URL = "https://www.bookdelivery.com"
DELAY = 3 
OUTPUT_FILE = 'output/books_raw.csv'
JSON_FILE = 'output/books_raw.json'

def setup_driver():
    chrome_options = Options()
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option('useAutomationExtension', False)
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
    chrome_options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36")
    service = Service(ChromeDriverManager().install())
    return webdriver.Chrome(service=service, options=chrome_options)

def get_star_rating(soup):
    eval_list = soup.find('ul', class_='evaluacion')
    if not eval_list: return "None", 0
    counts = []
    for line in eval_list.find_all('li'):
        match = re.search(r'\((\d+)\)', line.get_text())
        counts.append(int(match.group(1)) if match else 0)
    total = sum(counts)
    if total == 0: return "None", 0
    weighted_sum = sum((5 - i) * counts[i] for i in range(len(counts)))
    average = weighted_sum / total
    return math.ceil(average * 100) / 100, total

def parse_book_page(driver, url, category_from):
    try:
        time.sleep(DELAY)
        driver.get(url)
        soup = BeautifulSoup(driver.page_source, 'lxml')
        
        title = soup.find('h1').get_text(strip=True) if soup.find('h1') else "None"
        price_tag = soup.find(class_="precio")
        price_nis = float(re.sub(r'[^\d.]', '', price_tag.get_text())) if price_tag else 0.0
        
        def get_meta(meta_id):
            tag = soup.find(id=meta_id)
            return tag.get_text(strip=True) if tag else "None"

        dim_text = get_meta('metadata-dimensiones')
        dim_vals = ", ".join(re.findall(r"[\d.]+", dim_text)) if dim_text != "None" else "None"
        dim_unit = re.search(r'[a-zA-Z]+$', dim_text.strip()).group() if dim_text != "None" and re.search(r'[a-zA-Z]+$', dim_text.strip()) else "None"
        
        syn_tag = soup.find(id='texto-descripcion')
        synopsis = syn_tag.get_text(strip=True) if syn_tag else ""
        
        rating, reviews = get_star_rating(soup)
        author_tags = soup.select('div#metadata-autor a') or soup.select('.author-name')
        
        return {
            "Title": title, "Category": category_from, "Categories": category_from,
            "Authors": ", ".join([a.get_text(strip=True) for a in author_tags]) if author_tags else "Unknown",
            "Price in NIS": math.ceil(price_nis * 100) / 100, 
            "Price in USD": math.ceil((price_nis / 3.01) * 100) / 100,
            "Year": get_meta('metadata-ano'), "Synopsis": synopsis,
            "Synopsis length": len(synopsis), "StarRating": rating, "NumberOfReviews": reviews,
            "Language": get_meta('metadata-idioma'), "Format": get_meta('metadata-encuadernación'),
            "Dimensions": dim_vals, "Dimensions unit": dim_unit, "Weight": "None", "Weight unit": "None",
            "ISBN/ISBN13": get_meta('metadata-isbn13'), "url": url
        }
    except: return None

def main():
    if not os.path.exists('output'): os.makedirs('output')
    
    # --- Step 1: Load existing data ---
    existing_urls = set()
    all_data = []
    if os.path.exists(OUTPUT_FILE):
        try:
            df_existing = pd.read_csv(OUTPUT_FILE)
            existing_urls = set(df_existing['url'].tolist())
            all_data = df_existing.to_dict(orient='records')
            print(f"Loaded {len(existing_urls)} existing books. Will skip them.")
        except Exception as e:
            print(f"Could not load existing file: {e}")

    driver = setup_driver()
    try:
        print("Opening browser...")
        driver.get(BASE_URL)
        input("Solve CAPTCHA if needed and press Enter...")

        soup = BeautifulSoup(driver.page_source, 'lxml')
        categories = []
        for li in soup.find_all('li', class_='category-li'):
            a = li.find('a')
            if a and a.has_attr('href'):
                url = a['href'] if a['href'].startswith('http') else BASE_URL + a['href']
                categories.append({'name': a.get_text(strip=True), 'url': url})

        # --- Step 2: Crawl and Skip ---
        for cat in categories:
            print(f"\n--- Category: {cat['name']} ---")
            for p in range(1, 6):
                page_url = f"{cat['url']}?page={p}"
                try:
                    driver.get(page_url)
                    time.sleep(2)
                    p_soup = BeautifulSoup(driver.page_source, 'lxml')
                    links = []
                    for div in p_soup.select('div.imagen'):
                        parent_a = div.find_parent('a')
                        if parent_a and parent_a.has_attr('href'):
                            links.append(parent_a['href'] if parent_a['href'].startswith('http') else BASE_URL + parent_a['href'])
                    
                    if not links: break
                    
                    for link in links:
                        if link in existing_urls:
                            continue # Skip!
                        
                        data = parse_book_page(driver, link, cat['name'])
                        if data:
                            all_data.append(data)
                            existing_urls.add(link)
                            print(f"  Added: {data['Title'][:30]}...")
                    
                    # Autosave after each page to be safe
                    pd.DataFrame(all_data).to_csv(OUTPUT_FILE, index=False)
                    
                except Exception as e:
                    print(f"  Error on page {p}: {e}")
                    continue

        # Final Save to JSON
        if all_data:
            df_final = pd.DataFrame(all_data)
            json_out = {"records": {"record": df_final.to_dict(orient='records')}}
            with open(JSON_FILE, 'w', encoding='utf-8') as f:
                json.dump(json_out, f, indent=4, ensure_ascii=False)
            print(f"\nSuccess! Total books in file: {len(all_data)}")

    finally:
        driver.quit()

if __name__ == "__main__":
    main()