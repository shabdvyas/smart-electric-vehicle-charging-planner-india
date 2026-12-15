"""Smart EV Charging Planner (India) - time, cost in Rs, trip stops."""
from dataclasses import dataclass
import math

@dataclass
class EV:
    name: str
    battery_kwh: float
    range_km: float          # claimed full-charge range
    max_dc_kw: float = 50
    @property
    def efficiency_km_per_kwh(self): return self.range_km / self.battery_kwh
    def usable_range_km(self, reserve_percent=10):
        return self.range_km * (1 - reserve_percent / 100)

@dataclass
class Charger:
    name: str
    power_kw: float
    tariff_rs_per_unit: float
    is_dc: bool = False

CHARGERS = [
    Charger("Home 15A socket (3.3 kW AC)", 3.3, 7.0),
    Charger("Home wallbox (7.2 kW AC)", 7.2, 7.0),
    Charger("Public AC (7.2 kW)", 7.2, 12.0),
    Charger("Public DC fast (25 kW)", 25, 18.0, is_dc=True),
    Charger("Highway DC fast (50 kW)", 50, 21.0, is_dc=True),
]

def charge_session(ev, charger, from_soc, to_soc=100, efficiency=0.9):
    """Returns (hours, kwh_from_grid, cost_rs). DC tapers hard above 80%."""
    if to_soc <= from_soc: raise ValueError("to_soc must exceed from_soc")
    power = min(charger.power_kw, ev.max_dc_kw) if charger.is_dc else charger.power_kw
    hours, energy = 0.0, 0.0
    soc = from_soc
    while soc < to_soc:
        step = min(5, to_soc - soc)
        taper = 1.0
        if charger.is_dc:
            if soc >= 90: taper = 0.25
            elif soc >= 80: taper = 0.45
            elif soc >= 60: taper = 0.8
        step_kwh = ev.battery_kwh * step / 100
        hours += step_kwh / (power * taper * efficiency)
        energy += step_kwh / efficiency
        soc += step
    return round(hours, 2), round(energy, 1), round(energy * charger.tariff_rs_per_unit)

def cost_per_km(ev, charger, petrol_price=105, petrol_mileage_kmpl=15):
    ev_cost = charger.tariff_rs_per_unit / (ev.efficiency_km_per_kwh * 0.9)
    petrol_cost = petrol_price / petrol_mileage_kmpl
    return round(ev_cost, 2), round(petrol_cost, 2)

def trip_plan(ev, distance_km, charger, start_soc=100, min_soc=15, charge_to=85):
    """Greedy stop planner: drive, charge to charge_to, repeat."""
    stops, remaining, soc = [], distance_km, start_soc
    range_now = ev.range_km * (soc - min_soc) / 100
    while remaining > range_now:
        remaining -= range_now
        hours, kwh, cost = charge_session(ev, charger, min_soc, charge_to)
        stops.append({"charge_to_percent": charge_to, "hours": hours,
                      "kwh": kwh, "cost_rs": cost,
                      "km_remaining_after": round(remaining)})
        soc = charge_to
        range_now = ev.range_km * (soc - min_soc) / 100
    return stops

def fmt_hours(hours):
    h = int(hours); m = round((hours - h) * 60)
    return f"{h}h {m:02d}m"

def main():
    print("=== Smart EV Charging Planner (India) ===")
    ev = EV("Compact EV SUV (example)", battery_kwh=40.5, range_km=437, max_dc_kw=50)
    print(f"{ev.name}: {ev.battery_kwh} kWh, {ev.range_km} km range, "
          f"{ev.efficiency_km_per_kwh:.1f} km/kWh")
    print("\nCharging 20% -> 80% (daily use) and 20% -> 100% (full):")
    for charger in CHARGERS:
        h80, kwh80, cost80 = charge_session(ev, charger, 20, 80)
        h100, _, cost100 = charge_session(ev, charger, 20, 100)
        ev_km, petrol_km = cost_per_km(ev, charger)
        print(f"  {charger.name:<32} 20-80%: {fmt_hours(h80):>7} Rs {cost80:>4} | "
              f"20-100%: {fmt_hours(h100):>7} Rs {cost100:>4} | Rs {ev_km}/km vs petrol Rs {petrol_km}/km")
    monthly_km = 1200
    home = CHARGERS[1]
    ev_km, petrol_km = cost_per_km(ev, home)
    print(f"\nMonthly {monthly_km} km: EV (home charging) Rs {ev_km*monthly_km:,.0f} "
          f"vs petrol Rs {petrol_km*monthly_km:,.0f} -> saves Rs {(petrol_km-ev_km)*monthly_km:,.0f}/month")
    print("\nHighway trip: 780 km (e.g. Jaipur -> Delhi -> Jaipur style run)")
    stops = trip_plan(ev, 780, CHARGERS[4])
    for i, s in enumerate(stops, 1):
        print(f"  Stop {i}: charge to {s['charge_to_percent']}% in {fmt_hours(s['hours'])}, "
              f"{s['kwh']} kWh, Rs {s['cost_rs']} ({s['km_remaining_after']} km still to go)")
    total_h = sum(s["hours"] for s in stops)
    total_rs = sum(s["cost_rs"] for s in stops)
    print(f"  Total: {len(stops)} stop(s), {fmt_hours(total_h)} charging, Rs {total_rs}")
    print("\nTip: daily 20-80% charging is kinder to the battery and much faster per km.")

if __name__ == "__main__":
    main()
