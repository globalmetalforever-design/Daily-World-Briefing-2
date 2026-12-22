DAILY WORLD BRIEFING — MORNING EDITION (GITHUB PAGES)

What changed in this edition
- All BBC feeds have been removed.
- Added Indian & regional sources: Times of India (Bengaluru, Mysuru, Hubballi, India, World, Tech, Science, Business), Republic World (India, World, Business), The Hindu (Bengaluru, Karnataka, National, Sci-Tech, Business), The New Indian Express (Bengaluru), The Indian Express, Citizen Matters Bengaluru, and Scroll.in.
- Dedicated regional hierarchy:
  * Standalone Bengaluru Desk on the front page and its own tab.
  * India Desk displays Rest of Karnataka first, followed by Rest of India (Bengaluru stories are routed into the Bengaluru Desk so they don't duplicate).
- Balanced global Technology & Science:
  * Replaced US-dominated feeds with The Register (UK/Global), Euronews Next, Phys.org, ScienceDaily, The Hindu, The Indian Express, and Times of India.
  * Round-robin source interleaving and gentle US-centric scoring adjustment give non-US and Indian stories equal prominence.
- New Metal & Music Desk:
  * Heavy metal & power metal news, concerts, tours, and new releases from Blabbermouth.net, MetalSucks, Angry Metal Guy, Loudwire, plus targeted Power Metal & Heavy Metal tour/release feeds.
  * Extracts publisher photos from RSS media tags, enclosures, and embedded HTML <img> tags.
  * To avoid copyright issues, no videos are re-hosted or embedded; release stories link directly to the original publisher.
- Fixed "Go to Top" arrow button anchored at the bottom-right of the browser window on desktop and mobile.
- Morning-ready GitHub Actions schedule: dedicated ~6:00 AM IST (00:30 UTC) run plus 4-hour updates.

One-time publishing steps (GitHub)
1. Extract daily-world-briefing.zip.
2. Upload the contents (index.html, scripts/, data/, .github/) to your repository's main branch, preserving folder structure (enable hidden items on Windows so .github is visible).
3. Settings > Pages: Deploy from branch "main", folder "/(root)".
4. Settings > Actions > General: Workflow permissions > "Read and write permissions".
5. Actions > "Update briefing feed" > "Run workflow" to populate data/news.json.
6. Open your GitHub Pages URL in any desktop or mobile browser.
