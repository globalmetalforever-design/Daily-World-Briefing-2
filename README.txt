DAILY WORLD BRIEFING — MORNING EDITION (GITHUB PAGES)

What changed in this upgraded build
- Newspaper-style layout: broadsheet typography, a top Lead Story, a dedicated standalone India Desk band right on the front page, a World Briefing grid, and compact columns for Technology, Science, and Business.
- Built for desktop web first, and automatically adapts cleanly to mobile browsers (no APK or app install required).
- Broader feed coverage (20 public RSS/Atom feeds):
  * World: BBC News, The Guardian, Al Jazeera, NPR World, DW World
  * India: The Hindu, The Indian Express, BBC News: India, Scroll.in
  * Technology: BBC Technology, Ars Technica, The Verge, The Indian Express Tech
  * Science: BBC Science, ScienceDaily, The Hindu Sci-Tech
  * Business: BBC Business, The Guardian Business, The Indian Express Business, The Hindu Business
- Smarter story curation in scripts/fetch_news.py (Python standard library only, no API keys):
  * Fetches feeds in parallel (much faster runs)
  * Parses both RSS 2.0 and Atom/ISO-8601 timestamps
  * Strips tracking query parameters and clusters duplicate coverage of the same story across outlets ("+1 source" / "+2 sources" badge)
  * Ranks stories by freshness + multi-source consensus + summary quality
  * Balances up to 24 stories per desk so no high-volume feed crowds out India or World
  * Extracts optional article thumbnails when provided by the feed
- Reader conveniences: instant search, Saved Stories bookmarking (localStorage), Light/Dark Edition toggle, relative timestamps, and an expandable feed-health indicator when any feed fails.
- Morning-ready schedule: dedicated ~6:00 AM IST (00:30 UTC) GitHub Actions run plus refreshes every 4 hours.

One-time publishing steps (GitHub)
1. Extract daily-world-briefing.zip.
2. Create a public GitHub repository (or update your existing daily-world-briefing repo).
3. Upload the CONTENTS of the extracted folder (index.html, scripts/, data/, .github/) — preserving the folder structure. On Windows, enable "Hidden items" so .github is visible.
4. Commit to the main branch.
5. In Settings > Pages, choose "Deploy from a branch", branch "main", folder "/(root)", and Save.
6. In Settings > Actions > General, set Workflow permissions to "Read and write permissions" and Save.
7. Open Actions > "Update briefing feed" and click "Run workflow" once to populate data/news.json.
8. Open your GitHub Pages URL in any desktop or mobile browser.

Customizing feeds
Edit the FEEDS list near the top of scripts/fetch_news.py to add or remove any RSS/Atom feed. Each tuple is:
  ("Category", "Publisher Name", "https://feed-url")
Valid categories: "World", "India", "Technology", "Science", "Business".

Note on publishers and terms
This site displays headlines and short excerpts supplied by publishers' public RSS/Atom feeds with links back to the original articles. Check individual publishers' feed terms before commercial or public redistribution.
