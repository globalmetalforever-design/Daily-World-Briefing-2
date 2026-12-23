DAILY WORLD BRIEFING (GITHUB PAGES)

What is included in this edition
- Clean masthead titled Daily World Briefing; main tab is "Front Page".
- Dedicated regional hierarchy:
  * Standalone Bengaluru Desk on the front page and its own tab.
  * India Desk displays Rest of Karnataka first, followed by Rest of India.
- 3-column front-page row: Business | Technology | Music.
  * Music shows Power Metal news, concerts, tours, photos, and release announcements only.
  * Videos link directly to the original publisher to avoid copyright issues.
- Dedicated Sports Desk showcase band (where the Music band previously sat):
  * Ordered Cricket first, followed by Local & India sports, then World sports.
- All BBC feeds excluded; balanced global Technology & Science feeds avoid US dominance.
- Indian sources include Times of India, Republic World, The Hindu, The New Indian Express, The Indian Express, Citizen Matters Bengaluru, and Scroll.in.
- Fixed "Go to Top" arrow button anchored at the bottom-right of the browser window.

Updating your existing GitHub repo
1. Extract daily-world-briefing.zip.
2. Upload and overwrite index.html and scripts/fetch_news.py in your repo's main branch.
3. GitHub Actions ("Update briefing feed") will run automatically and populate data/news.json.
4. Wait 1-2 minutes for GitHub Pages to redeploy, then hard-refresh with Ctrl+Shift+R.
