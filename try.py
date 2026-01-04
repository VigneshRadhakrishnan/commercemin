import pandas as pd
import time
import re
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import Select, WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

# Initialize Chrome
options = webdriver.ChromeOptions()
driver = webdriver.Chrome(options=options)
wait = WebDriverWait(driver, 35)

# The direct URL for the Matrix report
url = "https://tradestat.commerce.gov.in/ftpa/export_matrix_new"

def clean_value(text):
    """Splits '2,723.30 (7.22)' into ('2723.30', '7.22')"""
    try:
        match = re.search(r"([\d,.]+)\s*\(([\d,.]+)\)", text)
        if match:
            val = match.group(1).replace(',', '')
            share = match.group(2).replace(',', '')
            return val, share
        return text.replace(',', '').strip(), "0.00"
    except:
        return "0.00", "0.00"

def scrape_sample():
    try:
        print("Loading Matrix Page directly...")
        driver.get(url)
        
        # Wait for the specific Matrix Page header
        wait.until(EC.presence_of_element_located((By.XPATH, "//h5[contains(., 'Commodity x Country')]")))
        time.sleep(5) 

        # 1. Set Matrix Constants (Values verified from your HTML source)
        dim_dropdown = wait.until(EC.visibility_of_element_located((By.ID, "Ematrix")))
        Select(dim_dropdown).select_by_value("20")
        
        val_dropdown = wait.until(EC.visibility_of_element_located((By.ID, "ReportMe")))
        Select(val_dropdown).select_by_value("2") # US$ Millions
        print("Constants set: Dimension=20, Values=US$ Millions")

        target_periods = [("2025", "11"), ("2024", "11")]
        all_results = []

        for yr, mon in target_periods:
            retries = 3
            while retries > 0:
                try:
                    print(f"--- Processing {mon}/{yr} (Attempt {4-retries}) ---")
                    
                    # Select Year
                    year_select = Select(driver.find_element(By.ID, "YearMe"))
                    year_select.select_by_value(yr)
                    time.sleep(3) 
                    
                    # Select Month
                    month_select = Select(driver.find_element(By.ID, "MonthMe"))
                    month_select.select_by_value(mon)
                    
                    # 2. Clicking Submit
                    submit_btn = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "button[type='submit'].btn.mb-1")))
                    driver.execute_script("arguments[0].click();", submit_btn)
                    print("Submit clicked.")

                    # 3. Wait for the dynamic table content
                    wait.until(EC.presence_of_element_located((By.XPATH, "//td[contains(., 'PETROLEUM PRODUCTS')]")))
                    time.sleep(3) 

                    # 4. FIXED Data Extraction Logic
                    table = driver.find_element(By.TAG_NAME, "table")
                    rows = table.find_elements(By.TAG_NAME, "tr")
                    
                    # Row 2 (index 2) contains country names like 'U S A'
                    header_row = rows[2] 
                    countries = [c.text.strip().replace('\n', ' ') for c in header_row.find_elements(By.TAG_NAME, "td") if c.text.strip()]
                    num_countries = len(countries)
                    print(f"Found {num_countries} countries.")

                    # Data rows now start at rows[3]
                    for row in rows[3:]:
                        cells = row.find_elements(By.TAG_NAME, "td")
                        # Data rows must have S.No and Commodity plus country/total columns
                        if len(cells) < (num_countries + 2): continue
                        
                        s_no = cells[0].text.strip()
                        commodity = cells[1].text.strip()
                        
                        # Only process actual data rows (skip sub-totals/totals)
                        if not s_no.isdigit(): continue

                        row_entry = {"Month": mon, "Year": yr, "S.No": s_no, "Commodity": commodity}

                        # Dynamically map 20 country columns using names from Row 2
                        for i in range(num_countries):
                            val, share = clean_value(cells[i+2].text.strip())
                            row_entry[f"{countries[i]}_Value"] = val
                            row_entry[f"{countries[i]}_Share"] = share
                        
                        # Capture the extra total columns on the right
                        # Sub-total of 20 countries
                        sub_val, _ = clean_value(cells[num_countries+2].text.strip())
                        row_entry["Subtotal_20_Countries"] = sub_val
                        
                        # Total Import of Commodity
                        total_val, _ = clean_value(cells[num_countries+3].text.strip())
                        row_entry["Total_Import_of_Commodity"] = total_val
                        
                        # % Share in India's Total Import
                        row_entry["Pct_Share_In_India_Total"] = cells[num_countries+4].text.strip()
                        
                        all_results.append(row_entry)
                    
                    print(f"Successfully scraped {len(all_results)} rows for {mon}/{yr}")
                    break 
                    
                except Exception as e:
                    print(f"Error encountered: {str(e)[:100]}. Retrying...")
                    driver.refresh()
                    time.sleep(8)
                    retries -= 1

        # Save to CSV
        df = pd.DataFrame(all_results)
        df.to_csv("india_exports_sample.csv", index=False)
        print("\nScrape complete! File 'india_exports_sample.csv' created.")

    finally:
        driver.quit()

if __name__ == "__main__":
    scrape_sample()