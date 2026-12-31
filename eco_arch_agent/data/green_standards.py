"""Strictly synthetic green-building & community architecture guideline corpus.

Used to seed the persistent SQLite vector store for semantic retrieval (RAG)
without requiring proprietary standards documents or external databases.
"""

from __future__ import annotations

SYNTHETIC_GREEN_STANDARDS: list[dict[str, str]] = [
    {
        "guideline_id": "ECO-GRN-01",
        "framework": "Synthetic EcoCommunity Standard",
        "category": "Green Spaces & Biophilia",
        "title": "Minimum Communal Green Space Ratio",
        "requirement": (
            "Allocate at least 30% of total parcel area to permeable vegetated green space "
            "combining ground-level social courtyards and accessible rooftop gardens to reduce "
            "urban heat-island effect and foster resident wellbeing."
        ),
        "target_metric": ">= 30% of lot area as vegetated green space",
    },
    {
        "guideline_id": "ECO-GRN-02",
        "framework": "Synthetic Biosolar Roof Guideline",
        "category": "Renewable Energy & Green Roof Synergy",
        "title": "Biosolar Elevated PV Over Native Sedum Roofs",
        "requirement": (
            "When rooftop solar photovoltaic arrays compete with rooftop gardens for space, "
            "install elevated biosolar racking (minimum 0.6 m clearance) above low-maintenance "
            "native sedum beds. Plant evapotranspiration cools PV panels and boosts solar yield "
            "while preserving up to 75% shared dual-use roof area."
        ),
        "target_metric": "Dual-use roof recovery up to 75% when rooftop solar conflicts with garden",
    },
    {
        "guideline_id": "ECO-WTR-01",
        "framework": "Synthetic Closed-Loop Water Standard",
        "category": "Greywater Recycling & Shared Laundry",
        "title": "Shared Laundry Greywater-to-Garden Closed Loop",
        "requirement": (
            "Route rinse-cycle greywater from centralized shared laundry facilities through a "
            "biological sand/membrane filtration unit to subsurface drip irrigation serving "
            "communal courtyards and green roofs. Centralized laundry reduces piping cost by "
            "60% compared to individual unit greywater plumbing."
        ),
        "target_metric": "Recover 65-75% of shared laundry wash volume for non-potable irrigation",
    },
    {
        "guideline_id": "ECO-WTR-02",
        "framework": "Synthetic Closed-Loop Water Standard",
        "category": "Rainwater Harvesting",
        "title": "Rooftop Rainwater Cistern Storage for Dry-Season Irrigation",
        "requirement": (
            "Capture rooftop stormwater via first-flush diverters into modular underground "
            "cisterns sized for 30 days of landscape irrigation demand, complementing recycled "
            "laundry greywater during seasonal dry spells."
        ),
        "target_metric": "Harvest >= 70% of effective roof catchment rainfall",
    },
    {
        "guideline_id": "ECO-ENR-01",
        "framework": "Synthetic Net-Zero Energy Guideline",
        "category": "Shared Laundry Efficiency",
        "title": "High-Efficiency Heat-Pump Shared Laundry Hub",
        "requirement": (
            "Replace individual in-unit resistance dryers with centralized ventless heat-pump "
            "washer/dryer pairs powered by rooftop solar PV during midday generation peaks, "
            "cutting laundry electricity consumption by approximately 45%."
        ),
        "target_metric": "1 washer/dryer pair per 12-16 residents; 45% energy savings vs in-unit",
    },
    {
        "guideline_id": "ECO-ENR-02",
        "framework": "Synthetic Net-Zero Energy Guideline",
        "category": "Passive Cooling & Envelope",
        "title": "Passive Courtyard Cooling and Solar Shading",
        "requirement": (
            "Orient shared coworking spaces along shaded vegetated courtyards with operable "
            "high-low cross-ventilation apertures and exterior solar louvers, reducing annual "
            "mechanical cooling electricity loads by 20-30%."
        ),
        "target_metric": "20-30% cooling load reduction via passive shading and cross-ventilation",
    },
    {
        "guideline_id": "ECO-SOC-01",
        "framework": "Synthetic Social Infrastructure Guideline",
        "category": "Shared Workspaces & Community",
        "title": "Daylit Communal Coworking Hub Sizing",
        "requirement": (
            "Provide a flexible shared coworking lounge sized at 1.2 to 2.0 sqm per resident "
            "(targeting seats for 15-25% of residents concurrently) positioned adjacent to the "
            "main green courtyard to encourage spontaneous social interaction and reduce home "
            "office floor-area duplication."
        ),
        "target_metric": ">= 15% concurrent resident seating; >= 75% spatial daylight autonomy",
    },
    {
        "guideline_id": "ECO-SOC-02",
        "framework": "Synthetic Social Infrastructure Guideline",
        "category": "Social Activation of Utility Spaces",
        "title": "Co-Located Laundry Cafe and Community Lounge",
        "requirement": (
            "Avoid isolating shared laundry rooms in windowless basements. Co-locate the "
            "shared laundry facility beside the ground-floor coworking terrace or courtyard "
            "with acoustic glazing so everyday chores foster neighbor connection."
        ),
        "target_metric": "Direct visual and pedestrian link between laundry, coworking, and courtyard",
    },
    {
        "guideline_id": "ECO-MAT-01",
        "framework": "Synthetic Low-Carbon Materials Guideline",
        "category": "Embodied Carbon",
        "title": "Mass Timber & Low-Carbon Concrete Hybrid Structure",
        "requirement": (
            "Use cross-laminated timber (CLT) floor slabs or SCM-blended low-carbon concrete "
            "with locally sourced masonry to reduce upfront embodied carbon by 30-40% compared "
            "to conventional Portland cement frames."
        ),
        "target_metric": "<= 350 kg CO2e/sqm upfront embodied carbon benchmark",
    },
    {
        "guideline_id": "ECO-DEN-01",
        "framework": "Synthetic Livability Benchmark",
        "category": "Residential Comfort & Density",
        "title": "Minimum Livable Residential Area in Co-Living Communities",
        "requirement": (
            "Maintain at least 18 sqm of net private residential space per resident even when "
            "rich shared amenities (coworking, laundry, kitchen lounges) are provided; below "
            "18 sqm/resident, increase floor count or reduce target population."
        ),
        "target_metric": ">= 18 sqm net residential area per resident",
    },
]
