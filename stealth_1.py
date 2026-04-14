import sys
import io
import random
import time
import requests
import os
from playwright.sync_api import sync_playwright
from playwright_stealth import Stealth

# Handle Hebrew encoding in the terminal
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

def human_click(element_locator):
    """
    Clicks a specific element with a tiny human-like pause.
    Removed wait_for_selector inside here to prevent redundant page scans.
    """
    element_locator.hover()
    time.sleep(random.uniform(0.1, 0.2)) # Brief "human" pause
    element_locator.click(delay=random.randint(50, 80))

# Settings & Locators
QUESTIONS_LOCATOR = ".px-0"
IMAGES_PATH = r"D:\VS-Code-Projects\Tamrurim_images"

# Ensure the image directory exists
if not os.path.exists(IMAGES_PATH):
    os.makedirs(IMAGES_PATH)

with sync_playwright() as p:
    # 1. Launch Browser - removed high slow_mo to eliminate global lag
    browser = p.chromium.launch(
        headless=False, 
        args=["--start-maximized"]
    )
    
    context = browser.new_context(no_viewport=True)
    page = context.new_page()

    # 2. Correct Stealth for version 2.0.3
    Stealth().apply_stealth_sync(page)

    for skip in range(0, 190, 10):
        url = f"https://www.gov.il/he/Departments/DynamicCollectors/theoryexamhe_data?skip={skip}"

        try:
            # 3. Use 'commit' to begin as soon as the HTML starts arriving
            page.goto(url, wait_until="commit") 
            
            # Wait for the questions to actually render
            page.wait_for_selector(QUESTIONS_LOCATOR, timeout=10000)
            
            questions = page.locator(QUESTIONS_LOCATOR)
            questions_count = questions.count()
            
            print(f"\n--- Processing Page: skip={skip} ({questions_count} questions found) ---")

            for i in range(questions_count):
                # Target the specific question box once
                question = questions.nth(i)
                
                # --- FAST DATA EXTRACTION ---
                # We pull text directly from the question container
                raw_title = question.locator(".row .col-12 .row").nth(0).inner_text().strip()
                question_number = raw_title[:4].strip()
                title_clean = raw_title[5:].strip()
                
                print(f"[{i+1}] Question {question_number}: {title_clean[::-1]}")

                # --- HUMAN INTERACTION ---
                # Click the answer button (this is the only part that needs to be "slow")
                correct_btn = question.locator(".blue-circle-before")
                if correct_btn.count() > 0:
                    human_click(correct_btn)

                # --- IMAGE LOGIC ---
                try:
                    img_locator = question.locator('img[src$=".jpg"]')
                    if img_locator.count() > 0:
                        src = img_locator.get_attribute("src")
                        if src.startswith("/"):
                            src = "https://www.gov.il" + src
                        
                        img_filename = f"question_{question_number}.jpg"
                        img_full_path = os.path.join(IMAGES_PATH, img_filename)
                        
                        # Only download if we don't have it
                        if not os.path.exists(img_full_path):
                            img_res = requests.get(src, timeout=5)
                            with open(img_full_path, "wb") as f:
                                f.write(img_res.content)
                except Exception:
                    pass # Skip image if it fails
                

                # --- ANSWER KEY LOGIC ---
                # 1. Wait briefly for the answers to be rendered inside the question box
                container = question.locator(".dy-collector-items-desc")
                
                # We give the browser a moment to populate the list
                try:
                    container.locator("ul li span").first.wait_for(state="attached", timeout=3000)
                except:
                    pass # If they don't appear, we move on to avoid a crash

                spans = container.locator("ul li span")
                count = spans.count()
                
                if count == 0:
                    print("    [!] No answers found for this question yet.")
                
                for j in range(count):
                    span = spans.nth(j)
                    text = span.inner_text().strip()
                    
                    # Print the answer text (Hebrew reversed for terminal)
                    print(f"    {j+1}. {text[::-1]}")
                    
                    # 2. Check for the ID which marks the correct answer
                    if span.get_attribute("id"):
                        print(f"    *** Correct Answer: {j+1} ***")
                # # --- ANSWER KEY LOGIC ---
                # spans = question.locator(".dy-collector-items-desc ul li span")
                # for j in range(spans.count()):
                #     span = spans.nth(j)
                #     # Check if this span has an ID (indicating it's the correct one)
                #     if span.get_attribute("id"):
                #         print(f"    -> Correct Answer Index: {j+1}")

        except Exception as e:
            print(f"Error on skip {skip}: {e}")
            continue

    print("\nScrape Complete.")
    browser.close()