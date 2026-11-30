from app.models.domain import Port, PortStatistics, Vessel

PORTS = [
    Port(
        id="halifax",
        name="Halifax Harbour",
        region="Nova Scotia, Canada",
        position=(-63.57, 44.65),
        zoom=11.6,
    ),
    Port(
        id="saint-john",
        name="Saint John Harbour",
        region="New Brunswick, Canada",
        position=(-66.06, 45.26),
        zoom=11.2,
    ),
    Port(
        id="vancouver",
        name="Port of Vancouver",
        region="British Columbia, Canada",
        position=(-123.12, 49.29),
        zoom=10.8,
    ),
]

VESSELS = [
    Vessel(
        id="ps-1042", name="Northstar Meridian", type="Container",
        position=(-63.548, 44.648), heading=72, speed_knots=12.4,
        destination="Halifax", estimated_arrival="14:35 AST",
        status="Under way", port_id="halifax",
    ),
    Vessel(
        id="ps-1078", name="Cedar Point", type="Cargo",
        position=(-63.571, 44.632), heading=338, speed_knots=8.7,
        destination="Saint John", estimated_arrival="18:10 AST",
        status="Under way", port_id="halifax",
    ),
    Vessel(
        id="ps-1106", name="Bluewater Resolve", type="Tanker",
        position=(-63.53, 44.675), heading=155, speed_knots=6.2,
        destination="Halifax", estimated_arrival="15:20 AST",
        status="Under way", port_id="halifax",
    ),
    Vessel(
        id="ps-1139", name="Atlantic Wayfarer", type="Passenger",
        position=(-63.602, 44.641), heading=25, speed_knots=10.1,
        destination="Portland", estimated_arrival="22:45 AST",
        status="Under way", port_id="halifax",
    ),
    Vessel(
        id="ps-1191", name="Granite Coast", type="Cargo",
        position=(-63.49, 44.61), heading=286, speed_knots=4.3,
        destination="Halifax", estimated_arrival="16:05 AST",
        status="Under way", port_id="halifax",
    ),
    Vessel(
        id="ps-1217", name="Keystone Mariner", type="Container",
        position=(-63.59, 44.692), heading=193, speed_knots=0,
        destination="Halifax", estimated_arrival="—",
        status="At anchor", port_id="halifax",
    ),
    Vessel(
        id="ps-1244", name="Silver Tern", type="Other",
        position=(-63.628, 44.663), heading=110, speed_knots=5.8,
        destination="Sydney", estimated_arrival="20:30 AST",
        status="Under way", port_id="halifax",
    ),
    Vessel(
        id="ps-1280", name="Harbourlight", type="Passenger",
        position=(-63.556, 44.618), heading=44, speed_knots=0,
        destination="Halifax", estimated_arrival="—",
        status="Moored", port_id="halifax",
    ),
    Vessel(
        id="ps-1325", name="Cape Breton Trader", type="Cargo",
        position=(-63.465, 44.648), heading=230, speed_knots=9.5,
        destination="Halifax", estimated_arrival="17:40 AST",
        status="Under way", port_id="halifax",
    ),
    Vessel(
        id="ps-1372", name="Tidal Crest", type="Tanker",
        position=(-63.615, 44.605), heading=308, speed_knots=7.1,
        destination="Saint John", estimated_arrival="21:15 AST",
        status="Under way", port_id="halifax",
    ),
    Vessel(
        id="ps-1401", name="Fundy Horizon", type="Container",
        position=(-66.052, 45.271), heading=205, speed_knots=10.8,
        destination="Halifax", estimated_arrival="19:25 AST",
        status="Under way", port_id="saint-john",
    ),
    Vessel(
        id="ps-1430", name="Pacific Linden", type="Cargo",
        position=(-123.105, 49.304), heading=144, speed_knots=7.3,
        destination="Vancouver", estimated_arrival="16:50 PST",
        status="Under way", port_id="vancouver",
    ),
]

STATISTICS = {
    "halifax": PortStatistics(
        port_id="halifax", active_vessels=24, arrivals_today=18,
        departures_today=12, average_turnaround_hours=31.6,
    ),
    "saint-john": PortStatistics(
        port_id="saint-john", active_vessels=8, arrivals_today=5,
        departures_today=4, average_turnaround_hours=28.1,
    ),
    "vancouver": PortStatistics(
        port_id="vancouver", active_vessels=37, arrivals_today=22,
        departures_today=19, average_turnaround_hours=34.2,
    ),
}
