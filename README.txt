DAILY WORLD BRIEFING (GITHUB PAGES)

Overview
- Uniform 3-column layout throughout.
- Concise daily briefing balanced 50% India (10 stories) / 50% World (10 stories):
  * India Desk: Karnataka first (5 stories — max 2 from Bengaluru), then Rest of India (5 stories), prioritizing Indian politics.
  * World Briefing: 10 stories with US/Trump stories strictly capped at 2. US politics is excluded from all other desks.
- 3-column row: Business (4), Technology (4), Music (5: trending pop, rap, & global music + 1-2 Power Metal stories, with a Top 10 Weekly US Songs link at the top).
- Sports Desk: balanced 6 stories in a 3-column grid — 2 Cricket, 2 Local/India (other sports), 2 World (other sports).
- Science: compact 4 stories in the Science tab.
- Zero BBC sources. Fixed Go to Top arrow at bottom-right.

Updating your GitHub repo
1. Extract daily-world-briefing.zip.
2. Upload and overwrite index.html and scripts/fetch_news.py in your main branch.
3. GitHub Actions ("Update briefing feed") will run automatically and populate data/news.json.
4. Wait 1-2 minutes, then hard-refresh with Ctrl+Shift+R.
