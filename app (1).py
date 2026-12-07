"""
Pakistani Vehicle Troubleshooting Assistant
-------------------------------------------
A rule-based diagnostic support app for common four-wheeled vehicles sold
and/or assembled in Pakistan. Likelihood scores are heuristic, not measured
failure probabilities or a substitute for a qualified mechanic.

Run:
    pip install -r requirements.txt
    streamlit run app.py
"""

from dataclasses import dataclass
from typing import Dict, List, Set, Tuple
import re
import streamlit as st

st.set_page_config(
    page_title="Pakistan Vehicle Troubleshooting Assistant",
    page_icon="🚗",
    layout="wide",
)

# Curated vehicle catalogue. Availability/assembly status can vary by model year.
VEHICLES = {
    "Suzuki": {
        "Alto": ["660cc petrol"],
        "Cultus": ["1000cc petrol"],
        "Wagon R": ["1000cc petrol"],
        "Swift": ["1200cc petrol"],
        "Bolan": ["800cc petrol"],
        "Ravi": ["800cc petrol"],
    },
    "Toyota": {
        "Corolla": ["1300cc petrol", "1600cc petrol", "1800cc petrol"],
        "Yaris": ["1300cc petrol", "1500cc petrol"],
        "Hilux": ["2.8L diesel", "2.7L petrol"],
        "Fortuner": ["2.7L petrol", "2.8L diesel"],
    },
    "Honda": {
        "City": ["1200cc petrol", "1300cc petrol", "1500cc petrol"],
        "Civic": ["1500cc turbo petrol", "1800cc petrol"],
        "BR-V": ["1500cc petrol"],
    },
    "Kia": {
        "Picanto": ["1000cc petrol"],
        "Sportage": ["2000cc petrol", "1600cc turbo petrol"],
    },
    "Hyundai": {
        "Elantra": ["2000cc petrol"],
        "Tucson": ["2000cc petrol", "1600cc turbo petrol"],
        "Porter H-100": ["2.6L diesel"],
    },
    "Changan": {
        "Alsvin": ["1300cc petrol", "1500cc petrol"],
        "Oshan X7": ["1500cc turbo petrol"],
    },
    "Other / imported": {
        "Other four-wheeler": ["Petrol", "Diesel", "Hybrid", "Not sure"],
    },
}

SYMPTOMS = [
    "Engine does not start",
    "Engine cranks but does not start",
    "Clicking sound when starting",
    "Slow or weak cranking",
    "Engine stalls while driving",
    "Rough idle / engine vibration",
    "Engine misfires / jerks",
    "Loss of power / weak acceleration",
    "Poor fuel average",
    "Engine overheating",
    "Temperature gauge fluctuates",
    "White smoke from exhaust",
    "Black smoke from exhaust",
    "Blue smoke from exhaust",
    "Check-engine light is on",
    "Battery warning light is on",
    "Oil pressure warning light is on",
    "Brake warning light is on",
    "Brake pedal feels soft",
    "Grinding or squealing while braking",
    "Steering is heavy",
    "Vehicle pulls to one side",
    "Clunking / knocking from suspension",
    "Tyres wear unevenly",
    "AC is not cooling",
    "AC works intermittently",
    "Fuel smell",
    "Visible fluid leak",
    "Gear shifting is difficult",
    "Automatic transmission slips / jerks",
    "Unusual noise from wheels",
    "Excessive exhaust noise",
]

# Each diagnostic rule has symptom weights, an explanation, safe checks,
# professional checks, and a severity level.
RULES = [
    dict(id="battery", title="Weak or discharged battery",
         symptoms={"Engine does not start": 3, "Clicking sound when starting": 4,
                   "Slow or weak cranking": 5, "Battery warning light is on": 1},
         causes="Battery charge is low, battery is ageing, or a terminal is loose/corroded.",
         checks=["Switch off accessories and observe whether the starter turns slowly.",
                 "Look for loose or visibly corroded battery terminals; do not bridge terminals.",
                 "If available, have battery voltage and a load test checked."],
         workshop=["Test battery health and charging voltage; clean and tighten terminals correctly."],
         severity="medium", tags={"all"}),
    dict(id="starter", title="Starter motor / starter circuit fault",
         symptoms={"Engine does not start": 2, "Clicking sound when starting": 3,
                   "Slow or weak cranking": 2},
         causes="Starter motor, solenoid, relay, ignition switch, wiring, or earth connection may be faulty.",
         checks=["Note whether there is one click, repeated clicks, or no sound.",
                 "Check whether dashboard lights remain bright during the start attempt.",
                 "Avoid repeated long cranking attempts."],
         workshop=["Check starter current draw, relay, wiring, engine ground, and starter motor."],
         severity="medium", tags={"all"}),
    dict(id="fuel_delivery", title="Fuel delivery problem",
         symptoms={"Engine cranks but does not start": 4, "Engine stalls while driving": 2,
                   "Loss of power / weak acceleration": 2, "Engine misfires / jerks": 2},
         causes="Low fuel pressure, clogged filter, weak pump, blocked line, or contaminated fuel.",
         checks=["Confirm the fuel level; do not rely only on a possibly faulty gauge.",
                 "Think about whether the issue began after refuelling.",
                 "Do not inspect fuel lines near sparks, cigarettes, or hot surfaces."],
         workshop=["Measure fuel pressure and inspect the pump, filter, injectors, and fuel quality."],
         severity="high", tags={"petrol", "diesel", "hybrid"}),
    dict(id="ignition", title="Ignition system fault",
         symptoms={"Engine cranks but does not start": 3, "Rough idle / engine vibration": 3,
                   "Engine misfires / jerks": 4, "Loss of power / weak acceleration": 2,
                   "Poor fuel average": 1},
         causes="Spark plugs, ignition coils, plug leads, or related wiring may be worn or failing.",
         checks=["Notice whether the engine shakes more under acceleration.",
                 "Check whether the check-engine light flashes; a flashing light can indicate a damaging misfire.",
                 "Do not touch ignition components while the engine is running."],
         workshop=["Scan for misfire codes and inspect plugs, coils, and ignition wiring."],
         severity="high", tags={"petrol"}),
    dict(id="air_filter", title="Restricted air intake / dirty air filter",
         symptoms={"Loss of power / weak acceleration": 2, "Poor fuel average": 2,
                   "Black smoke from exhaust": 2},
         causes="A dirty air filter or restricted intake can reduce airflow and affect combustion.",
         checks=["With the engine off and cool, visually inspect the air-filter element if accessible.",
                 "Check that the air intake is not blocked by leaves, cloth, or debris."],
         workshop=["Replace the filter if restricted and inspect intake ducting and sensors."],
         severity="low", tags={"all"}),
    dict(id="cooling", title="Cooling-system fault / coolant loss",
         symptoms={"Engine overheating": 5, "Temperature gauge fluctuates": 4,
                   "Visible fluid leak": 2, "White smoke from exhaust": 1},
         causes="Low coolant, leaks, radiator blockage, thermostat, cooling fan, water pump, or radiator-cap fault.",
         checks=["If the temperature is high, stop safely, switch off the engine, and let it cool.",
                 "Never open a hot radiator or coolant reservoir cap.",
                 "From a safe distance, look for coolant puddles or steam; do not touch hot parts."],
         workshop=["Pressure-test the cooling system and check fan operation, thermostat, radiator, and water pump."],
         severity="critical", tags={"all"}),
    dict(id="head_gasket", title="Possible head-gasket / internal engine leak",
         symptoms={"White smoke from exhaust": 3, "Engine overheating": 2,
                   "Temperature gauge fluctuates": 2, "Visible fluid leak": 1,
                   "Rough idle / engine vibration": 1},
         causes="Coolant may be entering a cylinder or combustion gases may be entering the cooling system. White vapour on a cold start alone can be normal condensation.",
         checks=["Do not continue driving if overheating or coolant is disappearing.",
                 "Observe whether dense white exhaust continues after the engine is fully warm.",
                 "Do not remove the radiator cap while hot."],
         workshop=["Perform a cooling-system pressure test, combustion-gas test, and compression/leak-down tests."],
         severity="critical", tags={"all"}),
    dict(id="oil", title="Low oil level / lubrication problem",
         symptoms={"Oil pressure warning light is on": 5, "Engine overheating": 1,
                   "Clunking / knocking from suspension": 0},
         causes="Low engine oil, oil leak, incorrect oil, blocked pickup/filter, or oil-pump fault.",
         checks=["If the oil-pressure warning light stays on with the engine running, stop the engine immediately.",
                 "On level ground with the engine off, check the dipstick if the vehicle has one.",
                 "Look for fresh oil beneath the parked vehicle without going underneath it."],
         workshop=["Check oil level/condition, leaks, filter, pressure with a mechanical gauge, and oil pump."],
         severity="critical", tags={"all"}),
    dict(id="charging", title="Alternator / charging-system fault",
         symptoms={"Battery warning light is on": 5, "Engine stalls while driving": 1,
                   "Slow or weak cranking": 1},
         causes="Alternator, belt, wiring, fuse, or battery connection may not be charging correctly.",
         checks=["Reduce electrical loads and arrange a prompt inspection.",
                 "Look for a visibly damaged or missing accessory belt only with the engine off.",
                 "Do not disconnect the battery while the engine is running."],
         workshop=["Test alternator output, belt condition/tension, fuses, and wiring."],
         severity="high", tags={"all"}),
    dict(id="sensors", title="Engine sensor / electronic control issue",
         symptoms={"Check-engine light is on": 4, "Rough idle / engine vibration": 2,
                   "Poor fuel average": 2, "Loss of power / weak acceleration": 2,
                   "Engine stalls while driving": 2},
         causes="A sensor, wiring connection, throttle body, or engine-control input may be faulty.",
         checks=["Record when the warning light appears and whether performance changes.",
                 "Check the fuel cap is properly tightened if the vehicle has a conventional cap.",
                 "Do not replace sensors based only on the warning light."],
         workshop=["Read OBD fault codes and live data, then test the circuit before replacing parts."],
         severity="medium", tags={"all"}),
    dict(id="injectors", title="Injector / combustion-system issue",
         symptoms={"Rough idle / engine vibration": 2, "Engine misfires / jerks": 3,
                   "Black smoke from exhaust": 3, "Poor fuel average": 2,
                   "Loss of power / weak acceleration": 2},
         causes="Dirty, leaking, or poorly operating injectors or incorrect fuel pressure may affect combustion.",
         checks=["Note whether the symptom is worse at idle, under load, or after refuelling.",
                 "Use the fuel grade specified in the owner's manual."],
         workshop=["Check injector balance/spray, fuel pressure, and relevant fault codes."],
         severity="medium", tags={"petrol", "diesel"}),
    dict(id="diesel_glow", title="Diesel cold-start / glow-plug issue",
         symptoms={"Engine cranks but does not start": 2, "Slow or weak cranking": 1,
                   "White smoke from exhaust": 1, "Rough idle / engine vibration": 1},
         causes="On a diesel engine, glow plugs or their control circuit may be weak, especially during cold starts.",
         checks=["Note whether starting is worse in cold weather and whether the glow-plug indicator behaves normally.",
                 "Allow the normal preheat cycle to finish before starting."],
         workshop=["Test glow plugs, relay/module, wiring, and diesel fuel-system condition."],
         severity="medium", tags={"diesel"}),
    dict(id="turbo", title="Possible turbocharger / boost leak",
         symptoms={"Loss of power / weak acceleration": 3, "Black smoke from exhaust": 2,
                   "Excessive exhaust noise": 1},
         causes="A split boost hose, intercooler leak, control fault, or turbocharger problem may reduce boost.",
         checks=["Note any new whistling, hissing, or sudden loss of power.",
                 "Avoid hard acceleration until inspected."],
         workshop=["Pressure-test intake/boost hoses and inspect turbo controls and lubrication."],
         severity="high", tags={"turbo", "diesel"}),
    dict(id="exhaust", title="Exhaust restriction / exhaust-system fault",
         symptoms={"Loss of power / weak acceleration": 2, "Excessive exhaust noise": 4,
                   "Black smoke from exhaust": 1},
         causes="Exhaust leak, damaged silencer, or restricted catalytic/particulate filter may be involved.",
         checks=["Note whether the noise comes from the engine bay or rear of the vehicle.",
                 "Do not touch exhaust components; they become extremely hot."],
         workshop=["Inspect exhaust leaks and measure back-pressure; check emissions-system faults."],
         severity="medium", tags={"all"}),
    dict(id="engine_mount", title="Worn engine / transmission mount",
         symptoms={"Rough idle / engine vibration": 2, "Clunking / knocking from suspension": 1},
         causes="A worn mount can allow excessive engine movement and transmit vibration to the body.",
         checks=["Notice whether vibration changes between Park/Neutral and Drive (automatic vehicles).",
                 "Do not place hands near moving engine components."],
         workshop=["Inspect engine and transmission mounts under controlled workshop conditions."],
         severity="low", tags={"all"}),
    dict(id="brake_fluid", title="Brake hydraulic fault / low brake fluid",
         symptoms={"Brake pedal feels soft": 5, "Brake warning light is on": 4,
                   "Visible fluid leak": 2},
         causes="Low brake fluid, air in the hydraulic system, a leak, or a master-cylinder fault may reduce braking.",
         checks=["Do not drive the vehicle if the pedal feels soft or braking is reduced.",
                 "Look for fluid near the wheels or beneath the vehicle from a safe position.",
                 "Do not assume topping up fluid makes the vehicle safe."],
         workshop=["Tow the vehicle for leak inspection, hydraulic diagnosis, and correct bleeding/repair."],
         severity="critical", tags={"all"}),
    dict(id="brake_pads", title="Worn brake pads / rotor issue",
         symptoms={"Grinding or squealing while braking": 4, "Vehicle pulls to one side": 1},
         causes="Worn pads, scored rotors, a sticking caliper, or debris may cause brake noise.",
         checks=["If grinding is severe or braking changes, stop driving and arrange recovery.",
                 "Note whether noise occurs only while braking or continuously."],
         workshop=["Inspect pads, discs, calipers, hoses, and wheel-end components."],
         severity="high", tags={"all"}),
    dict(id="alignment", title="Wheel alignment / tyre pressure issue",
         symptoms={"Vehicle pulls to one side": 4, "Tyres wear unevenly": 4,
                   "Steering is heavy": 1},
         causes="Incorrect tyre pressure, alignment, tyre damage, or worn suspension parts can cause pulling and uneven wear.",
         checks=["Check tyre pressures against the vehicle placard when tyres are cold.",
                 "Look for visible tyre damage or a bulge; do not drive on a damaged tyre."],
         workshop=["Check tyre condition, wheel balance, alignment, and suspension joints."],
         severity="medium", tags={"all"}),
    dict(id="suspension", title="Suspension / steering component wear",
         symptoms={"Clunking / knocking from suspension": 4, "Steering is heavy": 2,
                   "Tyres wear unevenly": 2, "Vehicle pulls to one side": 2},
         causes="Worn bushes, ball joints, tie-rod ends, shocks, steering components, or low power-steering assistance may be responsible.",
         checks=["Note whether the sound occurs over bumps, while turning, or during braking.",
                 "If steering suddenly becomes difficult or loose, stop in a safe place."],
         workshop=["Inspect steering rack, joints, bushes, shocks, springs, and power-steering system."],
         severity="high", tags={"all"}),
    dict(id="wheel_bearing", title="Possible wheel-bearing / tyre fault",
         symptoms={"Unusual noise from wheels": 4, "Vehicle pulls to one side": 1,
                   "Tyres wear unevenly": 1},
         causes="A worn wheel bearing or damaged/uneven tyre can create humming, rumbling, or vibration.",
         checks=["Note whether the sound changes with road speed or while turning.",
                 "Check tyres visually for damage; avoid high-speed driving until assessed."],
         workshop=["Inspect wheel bearings, tyres, wheel nuts, and brake drag."],
         severity="high", tags={"all"}),
    dict(id="ac_refrigerant", title="AC refrigerant / compressor / condenser issue",
         symptoms={"AC is not cooling": 4, "AC works intermittently": 2},
         causes="Low refrigerant from a leak, compressor fault, condenser airflow problem, or pressure-control fault may reduce cooling.",
         checks=["Check whether cabin airflow is strong even though the air is warm.",
                 "Notice whether cooling changes at idle versus while moving."],
         workshop=["Check system pressures, leak-test with approved equipment, and inspect compressor and fans."],
         severity="low", tags={"all"}),
    dict(id="ac_airflow", title="Cabin filter / blower airflow issue",
         symptoms={"AC is not cooling": 2, "AC works intermittently": 2},
         causes="A clogged cabin filter, blower motor, resistor/controller, or airflow-door issue can reduce airflow.",
         checks=["Compare airflow at different fan speeds.",
                 "If airflow is weak, inspect the cabin filter if the owner's manual provides access."],
         workshop=["Inspect cabin filter, blower, resistor/controller, and blend/recirculation doors."],
         severity="low", tags={"all"}),
    dict(id="transmission", title="Transmission fluid / control / mechanical issue",
         symptoms={"Gear shifting is difficult": 4, "Automatic transmission slips / jerks": 5,
                   "Loss of power / weak acceleration": 1},
         causes="Incorrect/low fluid, clutch wear, mounts, solenoids, sensors, or internal transmission faults may be involved.",
         checks=["Note whether the problem occurs cold, hot, or in a particular gear.",
                 "Do not force the selector or continue driving if the transmission slips badly.",
                 "Use only the specified transmission fluid; many modern units require a precise procedure."],
         workshop=["Scan transmission modules and inspect fluid condition/level using the manufacturer procedure."],
         severity="high", tags={"all"}),
    dict(id="fuel_leak", title="Possible fuel leak",
         symptoms={"Fuel smell": 5, "Visible fluid leak": 1},
         causes="A leaking fuel line, injector seal, tank, or filler connection may create a fire hazard.",
         checks=["Stop the engine, avoid flames/smoking, and move people away from the vehicle.",
                 "Do not start the vehicle or attempt a DIY fuel-line repair."],
         workshop=["Arrange recovery and have the fuel system leak-tested and repaired."],
         severity="critical", tags={"petrol", "diesel", "hybrid"}),
    dict(id="oil_smoke", title="Possible oil burning / engine wear",
         symptoms={"Blue smoke from exhaust": 5, "Poor fuel average": 1},
         causes="Oil may be entering combustion through piston rings, valve seals, or a turbocharger seal.",
         checks=["Check engine-oil level only when safe and according to the owner's manual.",
                 "Note whether blue smoke occurs on start-up, acceleration, or overrun."],
         workshop=["Check crankcase ventilation, turbo (if fitted), compression, and leak-down."],
         severity="high", tags={"all"}),
    dict(id="diesel_smoke", title="Diesel air/fuel or injection fault",
         symptoms={"Black smoke from exhaust": 3, "Loss of power / weak acceleration": 2,
                   "Poor fuel average": 1},
         causes="Air restriction, injector fault, boost leak, EGR issue, or fuel-system calibration may cause excess soot.",
         checks=["Avoid heavy loads and note whether smoke appears only under acceleration.",
                 "Check whether a warning light is also present."],
         workshop=["Scan engine codes and inspect intake, injectors, boost system, and emissions equipment."],
         severity="medium", tags={"diesel"}),
]

# Symptoms that require immediate stop / no-driving advice.
URGENT_SYMPTOMS = {
    "Engine overheating",
    "Oil pressure warning light is on",
    "Brake pedal feels soft",
    "Fuel smell",
}
URGENT_TEXT = {
    "Engine overheating": "Stop safely, switch off the engine, and let it cool. Do not open a hot cooling system.",
    "Oil pressure warning light is on": "Switch off the engine as soon as safely possible. Continuing can destroy the engine.",
    "Brake pedal feels soft": "Do not drive. Arrange towing because braking may fail.",
    "Fuel smell": "Switch off the engine, avoid sparks/flames, move away, and arrange professional recovery.",
}

def vehicle_tags(fuel: str, engine: str, model: str) -> Set[str]:
    tags = {"all"}
    f = fuel.lower()
    e = engine.lower()
    if "diesel" in f or "diesel" in e:
        tags.add("diesel")
    elif "petrol" in f or "petrol" in e:
        tags.add("petrol")
    elif "hybrid" in f or "hybrid" in e:
        tags.add("hybrid")
    if "turbo" in e or model in {"Oshan X7", "Tucson"}:
        tags.add("turbo")
    return tags

def diagnose(selected: List[str], notes: str, fuel: str, engine: str, model: str):
    """Return heuristic ranked causes. Scores are not calibrated probabilities."""
    selected_set = set(selected)
    ranked = []
    tags = vehicle_tags(fuel, engine, model)
    notes_l = notes.lower()

    for rule in RULES:
        matched = [(sym, weight) for sym, weight in rule["symptoms"].items()
                   if sym in selected_set and weight > 0]
        score = sum(weight for _, weight in matched)
        if score <= 0:
            continue

        # Apply modest relevance adjustments, never overriding observed symptoms.
        rule_tags = rule["tags"]
        if "all" not in rule_tags and not (rule_tags & tags):
            score *= 0.72
        if "diesel" in tags and rule["id"] in {"diesel_glow", "diesel_smoke"}:
            score *= 1.25
        if "petrol" in tags and rule["id"] == "ignition":
            score *= 1.15
        if "turbo" in tags and rule["id"] == "turbo":
            score *= 1.2

        # Small keyword hints from optional notes.
        keyword_map = {
            "battery": ["battery", "dim light", "terminal"],
            "fuel_delivery": ["after refuel", "fuel pump", "empty tank"],
            "cooling": ["coolant", "radiator", "steam", "temperature"],
            "brake_fluid": ["brake fluid", "pedal to floor", "leaking brake"],
            "alignment": ["tyre", "tire", "steering wheel", "alignment"],
            "ac_refrigerant": ["warm air", "gas", "refrigerant", "compressor"],
            "transmission": ["gear", "clutch", "transmission", "cv t", "cvt"],
        }
        if any(word in notes_l for word in keyword_map.get(rule["id"], [])):
            score *= 1.15

        ranked.append((score, rule, [s for s, _ in matched]))

    ranked.sort(key=lambda x: x[0], reverse=True)
    if not ranked:
        return []

    # Convert relative scores into normalized ranking shares, clearly labelled
    # as heuristic match scores rather than real-world probabilities.
    total = sum(item[0] for item in ranked)
    results = []
    for score, rule, matched in ranked[:7]:
        share = round((score / total) * 100)
        results.append({
            "rule": rule,
            "matched": matched,
            "score": share,
            "raw_score": round(score, 2),
        })
    return results

def main():
    st.title("🚗 Pakistan Vehicle Troubleshooting Assistant")
    st.caption("A rule-based first-check guide for common four-wheeled vehicles in Pakistan.")
    st.warning(
        "Safety: This app cannot inspect your vehicle or confirm a diagnosis. "
        "Scores are heuristic ranking indicators, not true failure probabilities. "
        "For brakes, steering, fuel leaks, overheating, or oil-pressure warnings, "
        "stop driving and seek professional help."
    )

    with st.sidebar:
        st.header("Vehicle details")
        make = st.selectbox("Make", list(VEHICLES.keys()))
        model = st.selectbox("Model", list(VEHICLES[make].keys()))
        engine = st.selectbox("Engine / variant", VEHICLES[make][model])
        year = st.selectbox("Model year", ["Not sure"] + [str(y) for y in range(2026, 1995, -1)])
        fuel = st.selectbox("Fuel type", ["Petrol", "Diesel", "Hybrid", "Not sure"])
        transmission = st.selectbox("Transmission", ["Manual", "Automatic", "CVT", "Not sure"])
        mileage = st.text_input("Approx. mileage (km)", placeholder="e.g. 85000")

    st.subheader("1. Describe the problem")
    st.write("Select all symptoms you have noticed. You can choose more than one.")
    selected = st.multiselect("Symptoms", SYMPTOMS, placeholder="Choose one or more symptoms...")
    notes = st.text_area(
        "Additional details (optional)",
        placeholder="When does it happen? Cold start or hot engine? At idle or while accelerating? Any recent repair or refuelling?",
        height=110,
    )

    col_a, col_b = st.columns([1, 1])
    with col_a:
        submitted = st.button("🔍 Analyse symptoms", type="primary", use_container_width=True)
    with col_b:
        reset = st.button("Clear selections", use_container_width=True)

    if reset:
        st.rerun()

    if submitted:
        if not selected and not notes.strip():
            st.error("Please select at least one symptom or enter some details.")
            return
        if not selected:
            st.info("For a meaningful ranking, select at least one symptom from the list. Free-text notes are not automatically interpreted as a diagnosis.")
            return

        st.divider()
        st.subheader("2. Diagnostic assessment")
        st.write(
            f"**Vehicle:** {make} {model} ({year}) · {engine} · {fuel} · "
            f"{transmission} · **Mileage:** {mileage or 'Not provided'} km"
        )

        urgent = [s for s in selected if s in URGENT_SYMPTOMS]
        if urgent:
            st.error("Urgent safety warning")
            for symptom in urgent:
                st.markdown(f"- **{symptom}:** {URGENT_TEXT[symptom]}")

        results = diagnose(selected, notes, fuel, engine, model)
        if not results:
            st.info("No matching rule was found. A mechanic should inspect the vehicle; provide an OBD scan report if a warning light is present.")
            return

        st.subheader("3. Potential causes ranked by symptom match")
        st.caption("The percentage is a normalized share among the rules matched in this session. It is not a statistical probability.")
        for index, item in enumerate(results, start=1):
            rule = item["rule"]
            with st.expander(
                f"#{index} · {rule['title']} — heuristic match score {item['score']}%",
                expanded=(index == 1),
            ):
                st.progress(item["score"] / 100)
                st.markdown(f"**Why it matched:** {rule['causes']}")
                st.markdown("**Symptoms matched:** " + ", ".join(item["matched"]))
                st.markdown("**Safe checks you can do:**")
                for step_no, step in enumerate(rule["checks"], start=1):
                    st.markdown(f"{step_no}. {step}")
                st.markdown("**What a workshop should check:**")
                for step_no, step in enumerate(rule["workshop"], start=1):
                    st.markdown(f"{step_no}. {step}")
                severity = rule["severity"]
                if severity == "critical":
                    st.error("Priority: Critical — do not continue driving if this issue is present.")
                elif severity == "high":
                    st.warning("Priority: High — arrange inspection promptly.")
                else:
                    st.info("Priority: Routine — arrange inspection if the symptom persists.")

        st.subheader("4. Recommended next steps")
        st.markdown(
            "1. Record when the symptom occurs (cold/hot engine, idle, acceleration, braking, or turning).\n"
            "2. Photograph dashboard warning lights and note any OBD-II fault codes.\n"
            "3. Share the vehicle's exact year, engine variant, mileage, and service history with the mechanic.\n"
            "4. Ask for test results before approving parts replacement; a fault code alone does not prove a component has failed."
        )
        st.info(
            "Pakistan-specific note: Parts, engine variants, and equipment can differ by model year, "
            "trim, and locally assembled versus imported unit. Confirm the exact variant using the "
            "registration book/VIN and owner's manual."
        )

    with st.expander("About this assistant"):
        st.write(
            "This prototype uses an editable expert-rule knowledge base. It does not connect to "
            "vehicle ECUs, manufacturer service databases, live parts catalogues, or a trained "
            "machine-learning model. Have a qualified technician verify every diagnosis."
        )

if __name__ == "__main__":
    main()
