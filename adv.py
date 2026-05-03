import asyncio
import pandas as pd
import re
import os
import random
from playwright.async_api import async_playwright

# ----------------- MOTS CLÉS -----------------
MOTS_CLES = [
    "GAEC maraîcher",
    "EARL maraîchage",
    "Exploitation agricole serres",
    "Serres maraîchères vente",
    "GAEC production légumes",
    "Exploitation maraîchère locale",
    "Serres agricoles production",
    "Agriculture sous serre",
    "EARL serres agricoles",
    "Producteur maraîcher tunnel",
    "Exploitation légumes abri",
    "Serres multichapelles EARL",
    "Maraîchage intensif GAEC",
]

# ----------------- ZONES -----------------
ZONES = [
    "Clairac ,France",
    "Tonneins ,France",
    "Sainte-Livrade-sur-Lot ,France",
    "Casseneuil ,France",
    "Monclar ,France",
    "Damazan ,France",
    "Aiguillon ,France",
    "Port-Sainte-Marie ,France",
    "Castelmoron-sur-Lot ,France",
    "Le Temple-sur-Lot ,France",
    "Fauillet ,France",
    "Lagruère ,France",
    "Villeton ,France",
    "Razimet ,France",
    "Granges-sur-Lot ,France",
    "Lafitte-sur-Lot ,France",
    "Bias ,France",
    "Pujols ,France",
    "Lédat ,France",
    "Saint-Sylvestre-sur-Lot ,France",
    "Cancon ,France",
    "Castillonnès ,France",
    "Monflanquin ,France",
    "Villeréal ,France",
    "Lauzun ,France",
    "Miramont-de-Guyenne ,France",
    "Allemans-du-Dropt ,France",
    "Duras ,France",
    "Eymet ,France",
    "Seyches ,France",
    "Beaugas ,France",
]
# ----------------- UTIL -----------------
def classify(text):
    t = text.lower()
    if "gaec" in t:
        return "GAEC"
    if "earl" in t:
        return "EARL"
    if "maraîch" in t:
        return "Maraîchage"
    if "serre" in t:
        return "Serres"
    return "Autre"


def clean(text):
    return text.strip() if text else "N/A"


# ----------------- PHONE (plus robuste) -----------------
async def extract_phone(page):
    try:
        el = page.locator('button:has-text("+")')
        count = await el.count()

        for i in range(count):
            txt = await el.nth(i).inner_text()
            if re.search(r'\+?\d[\d\s\-\(\)]{6,}', txt):
                return txt.strip()
    except:
        pass
    return "N/A"


# ----------------- WEBSITE -----------------
async def extract_website(page):
    try:
        el = page.locator('a[data-item-id="authority"]')
        if await el.count() > 0:
            return await el.first.get_attribute("href")
    except:
        pass
    return None


# ----------------- EMAIL -----------------
async def extract_email(context, url):
    if not url:
        return "N/A"

    try:
        p = await context.new_page()
        await p.goto(url, timeout=20000)

        html = await p.content()
        await p.close()

        emails = re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", html)

        return emails[0] if emails else "N/A"

    except:
        return "N/A"


# ----------------- SCRAPE LISTING -----------------
async def scrape_listing(page, context, query):

    print(f"\n🔎 {query}")

    await page.goto(f"https://www.google.com/maps/search/{query}")

    try:
        await page.click('button:has-text("Tout accepter")', timeout=3000)
    except:
        pass

    await page.wait_for_timeout(3000)

    results = []

    items = page.locator("a.hfpxzc")
    count = await items.count()

    print(f"📍 {count} résultats")

    limit = min(count, 8)  # optimisation vitesse

    for i in range(limit):

        try:
            await items.nth(i).click()
            await page.wait_for_timeout(random.randint(1500, 2500))

            # NOM
            try:
                nom = clean(await page.locator("h1.DUwDvf").inner_text())
            except:
                nom = "N/A"

            # ADRESSE
            try:
                adresse = clean(await page.locator('button[data-item-id="address"]').inner_text())
            except:
                adresse = "N/A"

            # GPS
            url = page.url
            gps = "N/A"
            m = re.search(r'@([\d\.\-]+),([\d\.\-]+)', url)
            if m:
                gps = f"{m.group(1)}, {m.group(2)}"

            # TELEPHONE / WEBSITE / EMAIL
            phone = await extract_phone(page)
            website = await extract_website(page)
            email = await extract_email(context, website)

            results.append({
                "Nom": nom,
                "Adresse": adresse,
                "GPS": gps,
                "Téléphone": phone,
                "Website": website,
                "Email": email,
                "Classification": classify(nom + adresse)
            })

            print(f"✔ {nom} | 📞 {phone} | 📧 {email}")

        except Exception as e:
            print("⚠ skip:", e)
            continue

    return results


# ----------------- MAIN -----------------
async def main():

    all_data = []

    async with async_playwright() as p:

        browser = await p.chromium.launch(
            headless=True,   # ⚡ plus rapide + moins bloqué
            args=["--no-sandbox"]
        )

        context = await browser.new_context()

        page = await context.new_page()

        for zone in ZONES:
            for mot in MOTS_CLES:

                query = f"{mot} {zone}"

                data = await scrape_listing(page, context, query)
                all_data.extend(data)

                await asyncio.sleep(2)

        await browser.close()

    # ----------------- EXPORT -----------------
    df = pd.DataFrame(all_data)

    if df.empty:
        print("❌ Aucun résultat")
        return

    df = df.drop_duplicates(subset=["Nom", "Téléphone"])

    file_name = "serres_agricoles_PRO.xlsx"
    df.to_excel(file_name, index=False)

    print("\n" + "="*60)
    print(f"✅ DONE: {len(df)} résultats")
    print(f"📁 {file_name}")
    print("="*60)


if __name__ == "__main__":
    asyncio.run(main())