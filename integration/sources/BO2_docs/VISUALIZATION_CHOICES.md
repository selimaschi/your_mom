# BO2 – Dangerous regions and locations: pages and chart choices

Rule followed: **one axis per page**, no axis repeated on another page, every page has a **dynamic story text** ("Key insight") and the synced **Year** dropdown (with "Select all").

| Page | Question (axis) | Visuals | Why this chart |
|---|---|---|---|
| BO2 Where | How many people are hurt, and in which local authorities? | 5 KPI cards, bubble map by local authority, bar chart Top 10 local authorities by adjusted KSI | Map = geography at a glance; horizontal bar = ranking with long names readable; KPIs = totals of the period |
| BO2 Deprivation | Are people from deprived areas hit harder? | Column chart severity rate by deprivation group; column chart share of KSI by group (fair share 30/40/30) | Few ordered categories → columns; % of grand total compares to the fair share |
| BO2 Risk Score | Which local authorities to invest in first? | Bar chart Risk Score (0–100); matrix region > police force > local authority with severity rate vs national (red = above) | Bar = ranking; matrix = drill-down hierarchy + conditional colour flag |
| BO2 Urban vs Rural | Are crashes more severe in rural areas? | Donut share of KSI urban/rural; column chart severity rate urban/rural | Donut = 2-part share of a whole; columns = compare two rates |
| BO2 Neighbourhoods | Which neighbourhoods (LSOA) have most KSI? | Bar chart Top 10 LSOA (label "Local authority (code)"); table of all LSOAs ranked | Bar = top ranking; table = exact values for every area |
| BO2 Hotspots (DBSCAN) | Where are the exact black spots (machine learning)? | Map of hotspot centres (bubble = KSI collisions), ranked table, slider (trigger) | Map = exact location; table = ranking + local authority; slider = what-if threshold |

Colours: orange = main measure; urban orange / rural purple on both Urban vs Rural charts; red = above national average.
