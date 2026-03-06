"""
AXIOM Seed Data Generator
Generates all synthetic industrial data: equipment, alarms, maintenance logs,
manual documents, SOPs, and historical resolutions.
Embeds manuals/SOPs/resolutions into ChromaDB.
Idempotent: safe to run multiple times.
"""

import os
import sys
import json
import random
import logging
from datetime import datetime, timedelta
from pathlib import Path

# Add backend dir to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / ".env")

from faker import Faker
from sqlalchemy.orm import Session
from models.database import engine, SessionLocal
from models.orm_models import (
    Base, Equipment, AlarmCode, MaintenanceLog, User,
    PromptPerformance
)
from passlib.context import CryptContext

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

fake = Faker()
random.seed(42)
Faker.seed(42)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# ─── CONSTANTS ────────────────────────────────────────────────────────────────

EQUIPMENT_TYPES = ["CNC", "CONV", "PRESS", "PUMP", "PLC"]

EQUIPMENT_DATA = [
    {"asset_tag": "CNC-001", "name": "CNC Milling Machine Alpha", "type": "CNC", "manufacturer": "Haas Automation", "model_number": "VF-2SS", "location": "Plant A / Line 1 / Machining Bay"},
    {"asset_tag": "CNC-002", "name": "CNC Turning Center", "type": "CNC", "manufacturer": "Mazak", "model_number": "QT-250", "location": "Plant A / Line 1 / Machining Bay"},
    {"asset_tag": "CNC-003", "name": "CNC Vertical Machining Center", "type": "CNC", "manufacturer": "Haas Automation", "model_number": "VF-4", "location": "Plant A / Line 2 / Machining Bay"},
    {"asset_tag": "CNC-004", "name": "CNC Swiss-Type Lathe", "type": "CNC", "manufacturer": "Citizen Machinery", "model_number": "L32-X8", "location": "Plant B / Line 1 / Precision Shop"},
    {"asset_tag": "CONV-001", "name": "Main Assembly Conveyor", "type": "CONV", "manufacturer": "Dorner", "model_number": "3200-Series", "location": "Plant A / Line 2 / Assembly Area"},
    {"asset_tag": "CONV-002", "name": "Parts Sorting Conveyor", "type": "CONV", "manufacturer": "Hytrol", "model_number": "EZLogic-190", "location": "Plant A / Line 3 / Sorting Station"},
    {"asset_tag": "CONV-003", "name": "Overhead Chain Conveyor", "type": "CONV", "manufacturer": "Jervis B. Webb", "model_number": "JBW-400C", "location": "Plant B / Line 2 / Paint Line"},
    {"asset_tag": "CONV-004", "name": "Belt Feeder Conveyor", "type": "CONV", "manufacturer": "Dorner", "model_number": "2200-Series", "location": "Plant A / Line 4 / Loading Dock"},
    {"asset_tag": "PRESS-001", "name": "Hydraulic Press 150T", "type": "PRESS", "manufacturer": "Enerpac", "model_number": "JSM-150", "location": "Plant B / Line 1 / Forming Area"},
    {"asset_tag": "PRESS-002", "name": "Pneumatic Stamping Press", "type": "PRESS", "manufacturer": "Aida", "model_number": "NSU-200", "location": "Plant B / Line 2 / Stamping Cell"},
    {"asset_tag": "PRESS-003", "name": "Hydraulic Bending Press", "type": "PRESS", "manufacturer": "LVD", "model_number": "PPEB-135", "location": "Plant B / Line 3 / Fabrication"},
    {"asset_tag": "PRESS-004", "name": "Cold Forging Press", "type": "PRESS", "manufacturer": "Schuler", "model_number": "MSD-630", "location": "Plant C / Line 1 / Forging Bay"},
    {"asset_tag": "PUMP-001", "name": "Coolant Circulation Pump", "type": "PUMP", "manufacturer": "Grundfos", "model_number": "CM-5-4", "location": "Plant A / Line 1 / Utility Room"},
    {"asset_tag": "PUMP-002", "name": "Hydraulic Power Unit Pump", "type": "PUMP", "manufacturer": "Parker Hannifin", "model_number": "PVP16", "location": "Plant B / Line 1 / Hydraulic Station"},
    {"asset_tag": "PUMP-003", "name": "Lubrication Oil Pump", "type": "PUMP", "manufacturer": "Lincoln Industrial", "model_number": "P203", "location": "Plant A / Line 2 / Lube Room"},
    {"asset_tag": "PUMP-004", "name": "Wastewater Transfer Pump", "type": "PUMP", "manufacturer": "Flygt", "model_number": "N3102", "location": "Plant C / Line 1 / Waste Treatment"},
    {"asset_tag": "PLC-001", "name": "Main Production PLC Panel", "type": "PLC", "manufacturer": "Allen-Bradley", "model_number": "ControlLogix 5580", "location": "Plant A / Line 1 / Control Room"},
    {"asset_tag": "PLC-002", "name": "Safety PLC System", "type": "PLC", "manufacturer": "Siemens", "model_number": "S7-1500F", "location": "Plant B / Line 1 / Safety Cabinet"},
    {"asset_tag": "PLC-003", "name": "SCADA Integration Panel", "type": "PLC", "manufacturer": "Rockwell Automation", "model_number": "ControlLogix 5570", "location": "Plant A / Control Center"},
    {"asset_tag": "PLC-004", "name": "Motion Control PLC", "type": "PLC", "manufacturer": "Beckhoff", "model_number": "CX2040", "location": "Plant B / Line 3 / Robot Cell"},
]

CRITICALITY_BY_TYPE = {
    "CNC": ["critical", "high", "high", "medium"],
    "CONV": ["high", "high", "medium", "medium"],
    "PRESS": ["critical", "critical", "high", "high"],
    "PUMP": ["critical", "high", "medium", "low"],
    "PLC": ["critical", "critical", "high", "high"],
}

STATUS_OPTIONS = ["operational", "operational", "operational", "degraded", "under_maintenance", "offline"]

ALARM_TEMPLATES = {
    "CNC": [
        {"code": "E-{n:04d}", "desc": "Motor overtemperature on axis {axis}", "severity": "critical",
         "causes": ["Inadequate coolant flow to motor", "Bearing failure causing friction", "Overload due to incorrect cutting parameters", "Cooling fan failure", "Ambient temperature too high"],
         "actions": ["Stop machine immediately", "Check coolant flow rate to spindle motor", "Inspect motor cooling fan operation", "Measure motor winding temperature with IR gun", "Check spindle load % in diagnostics"]},
        {"code": "E-{n:04d}", "desc": "Servo drive fault on axis {axis}", "severity": "critical",
         "causes": ["Drive overheating", "Encoder feedback loss", "Excessive axis load", "DC bus voltage fault", "Drive firmware corruption"],
         "actions": ["E-stop machine immediately", "Check servo drive LED error codes", "Verify encoder cable connections", "Inspect drive cooling vents", "Power cycle drive and check for recurrence"]},
        {"code": "ALM-{n:03d}", "desc": "Spindle vibration excessive", "severity": "warning",
         "causes": ["Tool imbalance or runout", "Worn spindle bearings", "Collet contamination", "Improper tool holder taper seating", "Resonance with workpiece fixture"],
         "actions": ["Reduce spindle RPM by 25%", "Check tool runout with dial indicator", "Inspect spindle taper for contamination", "Verify tool holder retention force", "Check workpiece clamping rigidity"]},
        {"code": "E-{n:04d}", "desc": "Coolant pressure low", "severity": "warning",
         "causes": ["Clogged coolant filter", "Pump wear or failure", "Coolant level too low", "Leaking coolant lines", "Blocked coolant nozzles"],
         "actions": ["Check coolant tank level", "Inspect and clean coolant filter", "Check pump operation", "Inspect lines for leaks", "Clear blocked nozzles with compressed air"]},
        {"code": "FAULT-{n:02d}", "desc": "ATC magazine jam", "severity": "critical",
         "causes": ["Tool holder contamination in pot", "Magazine drive motor failure", "Broken magazine drive chain", "Incorrect tool in pot position", "Hydraulic pressure fault"],
         "actions": ["E-stop immediately", "DO NOT attempt manual clearing while powered", "Follow ATC lockout procedure", "Check magazine drive motor fuse", "Inspect for broken tools or chips in magazine"]},
    ],
    "CONV": [
        {"code": "ALM-{n:03d}", "desc": "Belt slip detected", "severity": "warning",
         "causes": ["Belt tension too low", "Drive pulley worn or contaminated", "Belt worn and glazed", "Overload due to product jam", "Drive motor torque insufficient"],
         "actions": ["Stop conveyor", "Check belt tension per spec", "Inspect drive pulley condition", "Clear any product jam", "Check motor current draw"]},
        {"code": "FAULT-{n:02d}", "desc": "Drive motor overcurrent", "severity": "critical",
         "causes": ["Mechanical jam in conveyor", "Motor bearing failure", "Overloaded belt", "VFD fault", "Contactor failure"],
         "actions": ["Stop conveyor immediately", "Clear any mechanical obstructions", "Check motor temperature", "Inspect VFD fault codes", "Verify belt load is within rated capacity"]},
        {"code": "E-{n:04d}", "desc": "Emergency stop activated on zone {zone}", "severity": "critical",
         "causes": ["Personnel safety intervention", "Product overflow or jam", "Automatic safety detection", "Sensor fault triggering e-stop", "Wiring fault"],
         "actions": ["Identify who/what triggered e-stop", "Ensure area is safe before reset", "Follow emergency stop response SOP", "Check all zone sensors", "Document trigger cause before restart"]},
        {"code": "ALM-{n:03d}", "desc": "Photo eye sensor blocked or failed", "severity": "warning",
         "causes": ["Accumulated dust or debris on lens", "Sensor misalignment", "Product in sensor beam", "Wiring fault", "Sensor failure"],
         "actions": ["Clean sensor lens with lint-free cloth", "Check sensor alignment", "Clear any product blockage", "Verify sensor wiring", "Test sensor with hand pass"]},
    ],
    "PRESS": [
        {"code": "F-{n:03d}", "desc": "Hydraulic pressure below setpoint", "severity": "critical",
         "causes": ["Hydraulic pump wear", "Internal valve leakage", "Low hydraulic fluid level", "Pressure relief valve stuck open", "Clogged hydraulic filter"],
         "actions": ["Stop press operations immediately", "Check hydraulic fluid level", "Inspect pressure gauge reading", "Check filter differential pressure", "Inspect for external hydraulic leaks"]},
        {"code": "F-{n:03d}", "desc": "Die protection fault", "severity": "critical",
         "causes": ["Incorrect part positioning", "Die sensor malfunction", "Part feeding error", "Die contamination", "Sensor wiring fault"],
         "actions": ["Stop press immediately", "DO NOT cycle press with die protection fault", "Check part positioning in die", "Inspect die sensors", "Clear any contamination from die area"]},
        {"code": "ALM-{n:03d}", "desc": "Hydraulic oil temperature high", "severity": "warning",
         "causes": ["Oil cooler failure or bypass", "Excessive cycling rate", "Low oil level causing cavitation", "Dirty oil cooler fins", "Thermostat failure"],
         "actions": ["Reduce press cycling rate", "Check oil cooler operation", "Verify cooling water flow", "Inspect oil cooler fins for blockage", "Check hydraulic fluid level"]},
        {"code": "F-{n:03d}", "desc": "Slide position encoder fault", "severity": "critical",
         "causes": ["Encoder cable damage", "Encoder contamination", "Encoder mechanical failure", "Signal interference", "PLC input module fault"],
         "actions": ["Stop press immediately", "Check encoder cable routing for damage", "Inspect encoder mounting and coupling", "Check PLC input signal values", "Clean encoder if contaminated"]},
    ],
    "PUMP": [
        {"code": "E-{n:04d}", "desc": "Pump cavitation detected", "severity": "warning",
         "causes": ["Suction line restriction", "NPSH insufficient", "Fluid viscosity too high", "Air leak in suction line", "Pump speed too high for conditions"],
         "actions": ["Reduce pump speed if VFD controlled", "Check suction line for restrictions", "Verify fluid level in supply tank", "Inspect suction line for air leaks", "Check fluid temperature"]},
        {"code": "E-{n:04d}", "desc": "Seal leak detected", "severity": "critical",
         "causes": ["Mechanical seal face wear", "Seal face contamination", "Improper seal flush", "Shaft misalignment causing seal stress", "Incorrect seal for fluid"],
         "actions": ["Stop pump to prevent seal damage", "Isolate suction and discharge valves", "Check seal flush system operation", "Measure shaft runout", "Plan mechanical seal replacement per SOP"]},
        {"code": "ALM-{n:03d}", "desc": "Motor bearing temperature high", "severity": "warning",
         "causes": ["Lubrication failure", "Bearing overload", "Misalignment", "Contamination", "Bearing wear"],
         "actions": ["Check bearing temperature with IR thermometer", "Verify lubrication schedule compliance", "Check motor-pump alignment", "Listen for unusual noise (use stethoscope)", "Plan bearing replacement if temp >80°C"]},
        {"code": "E-{n:04d}", "desc": "Flow rate below minimum", "severity": "warning",
         "causes": ["Clogged strainer/filter", "Partially closed valve", "Pump impeller wear", "Air in system", "Process demand reduced"],
         "actions": ["Check flow meter reading vs setpoint", "Inspect suction strainer", "Verify all valves are in correct position", "Check for air entrainment", "Measure pump curve performance"]},
    ],
    "PLC": [
        {"code": "FAULT-{n:02d}", "desc": "I/O module communication fault", "severity": "critical",
         "causes": ["EtherNet/IP network disruption", "I/O module hardware failure", "Loose backplane connection", "Power supply issue to I/O rack", "Firmware incompatibility"],
         "actions": ["Check I/O module status LEDs", "Verify network switch connections", "Reseat I/O module in backplane", "Check rack power supply voltage", "Review PLC fault log"]},
        {"code": "FAULT-{n:02d}", "desc": "Program checksum mismatch", "severity": "critical",
         "causes": ["Corrupted program memory", "Unauthorized program change", "Power fault during program write", "Hardware memory failure", "Firmware update issue"],
         "actions": ["DO NOT clear fault until backup verified", "Compare running program to last known good backup", "Check PLC event log for cause", "Contact controls engineer immediately", "Have backup restore procedure ready"]},
        {"code": "ALM-{n:03d}", "desc": "UPS battery low", "severity": "warning",
         "causes": ["Battery age (>3 years)", "Frequent power outages depleting battery", "Battery not charging properly", "High ambient temperature affecting battery", "UPS overloaded"],
         "actions": ["Check UPS display for fault code", "Test battery under load", "Schedule battery replacement if >3 years", "Verify UPS charger is operational", "Reduce UPS load if overloaded"]},
        {"code": "E-{n:04d}", "desc": "Safety relay fault", "severity": "critical",
         "causes": ["Safety circuit broken", "E-stop button held or failed", "Light curtain interrupted", "Safety relay internal fault", "Wiring fault in safety loop"],
         "actions": ["STOP ALL OPERATIONS in affected zone", "Identify which safety device is faulted via PLC diagnostics", "DO NOT bypass safety relay", "Inspect E-stop buttons and light curtains", "Contact safety-qualified technician for reset"]},
    ],
}

MANUAL_CONTENT = {
    "CNC": {
        "Installation": """CNC MILLING MACHINE — INSTALLATION CHAPTER

SECTION 1: SITE PREPARATION
Minimum floor space: 3.5m × 4.0m clear working area. Floor flatness tolerance: ±0.5mm per 1000mm. Concrete thickness minimum 150mm, compressive strength ≥25 MPa. Isolate from vibration sources: minimum 5m from presses, compressors, or heavy-duty machinery.

ELECTRICAL REQUIREMENTS: 480V 3-phase, 60Hz supply. Minimum circuit capacity: 60A (VF-2SS), 100A (VF-4). Install dedicated disconnect within 1.5m of machine. Power quality: voltage variation ±5%, frequency ±1Hz. Install EMI filters on supply line if variable frequency drives are present in same circuit.

SECTION 2: LEVELING PROCEDURE
1. Position machine using forklift pockets or crane lifting hooks — never lift from the enclosure.
2. Place precision level (0.02mm/m sensitivity) on spindle head mounting face.
3. Adjust leveling pads until level reads <0.03mm/m in both X and Y directions.
4. Torque leveling pad locknuts to 120 N·m.
5. Allow machine to thermally stabilize for 24 hours before accepting leveling check.
6. Recheck level after first month of operation.

SECTION 3: COOLANT SYSTEM COMMISSIONING
Fill coolant tank to MAX mark with recommended water-soluble coolant at 8-10% concentration. Prime coolant pump by running for 30 seconds with drain plugged. Verify flow from all nozzle positions. Set coolant pressure: 40-60 PSI for standard operations.

SECTION 4: SPINDLE WARM-UP PROCEDURE
Mandatory before first cut each shift: Run spindle at 500 RPM × 5 min, 1000 RPM × 3 min, 2000 RPM × 2 min, 3000 RPM × 2 min. Do not exceed 80% max RPM during first 100 operating hours. Record thermal growth at full speed for compensation parameters.

Part Numbers Referenced: Leveling Pad Assembly: HP-LP-001, Coolant Filter Cartridge: CF-10-MICRO, Spindle Oil Reservoir Cap: SO-CAP-001""",

        "Troubleshooting": """CNC MILLING MACHINE — TROUBLESHOOTING CHAPTER

FAULT TREE: SPINDLE WON'T START
Root → Power present at drive?
  No → Check main disconnect, check incoming power, check drive fuse F3
  Yes → Drive fault LED lit?
    Yes → Read fault code on drive keypad
      F001: Overcurrent → Check motor winding resistance (spec: 2.1Ω phase-phase)
      F002: Overvoltage → Check incoming line voltage, check brake resistor
      F003: Overtemperature → Clean drive cooling vents, check ambient temp <40°C
      F007: Encoder fault → Check encoder cable (P/N: ENC-CABLE-S7), check encoder disk for damage
    No → Spindle inhibit active?
      Yes → Check: door interlock (LS1), lube OK signal (PSW1), coolant OK signal (FS1)
      No → Check control relay CR5, check PLC output O:1.7

SYMPTOM-TO-CAUSE TABLE:
| Symptom | Most Likely Cause | Second Cause | Test Procedure |
|---------|------------------|--------------|----------------|
| Rough finish on part | Tool wear | Spindle runout >0.005mm | Check tool with TIR gauge |
| Chatter on walls | Speed/feed wrong | Insufficient fixturing | Reduce feed 25%, increase RPM 10% |
| Z-axis drift after warm-up | Thermal growth uncompensated | Ball screw preload loss | Check G54 offsets vs reference part |
| Coolant not reaching cut | Clogged nozzle | Low coolant pressure | Remove nozzle, clear with 50PSI air |
| ATC slow or missing tools | Magazine encoder slip | Low air pressure | Check air pressure: min 85 PSI |
| Excessive spindle vibration | Tool imbalance | Bearing wear | Check runout at tool tip: max 0.003mm TIR |

PROCEDURE: REPLACING SPINDLE BELT (Part: SB-VF2-001)
WARNING: Lockout/Tagout required. Verify zero energy state before proceeding.
1. Remove spindle access panel (4× M8 bolts, 13mm socket).
2. Loosen belt tension by loosening motor mount bolts (2× M12, 19mm socket).
3. Slide motor toward spindle to release belt tension.
4. Remove old belt, noting routing path.
5. Install new belt (P/N: SB-VF2-001) in same routing.
6. Adjust tension: belt should deflect 8-10mm under 5 kg force at midspan.
7. Retorque motor mount bolts: 45 N·m.
8. Run spindle through warm-up cycle and check vibration.

PROCEDURE: CHECKING AXIS BACKLASH
Required tools: Dial indicator (0.001mm resolution), magnetic base.
1. Home all axes.
2. Move axis in positive direction 10mm.
3. Zero dial indicator against fixed reference.
4. Command axis -0.1mm, record reading.
5. Command axis +0.1mm, record reading.
6. Backlash = difference. Maximum allowable: 0.005mm. If >0.005mm, adjust ballscrew nut preload (L2 technician task).""",

        "Maintenance": """CNC MILLING MACHINE — MAINTENANCE CHAPTER

PREVENTIVE MAINTENANCE SCHEDULE:

DAILY (before each shift):
☐ Check coolant level and concentration (refractometer reading: 8-10° Brix)
☐ Inspect way wipers for damage — replace if cracked (P/N: WW-X-001, WW-Y-001, WW-Z-001)
☐ Check lubrication reservoir level (sight glass: maintain between MIN and MAX)
☐ Clean chip conveyor and chip collection bin
☐ Wipe down guideway covers — remove chips and coolant buildup
☐ Run spindle warm-up program (O9001) before first cut
☐ Verify air pressure: 85-110 PSI on inlet gauge

WEEKLY:
☐ Clean coolant filter basket (P/N: CF-10-MICRO) — replace if torn or clogged
☐ Check all axis limit switches for proper operation
☐ Inspect tool holders for wear, chips, or contamination
☐ Drain and clean coolant sump — refill to correct concentration
☐ Lubricate door seals with silicone grease (P/N: SG-LUBE-001)
☐ Back up CNC program memory to USB or network drive per SOP

MONTHLY:
☐ Measure spindle runout at taper (spec: <0.002mm TIR)
☐ Check axis repeatability: position 10 times, record max deviation (spec: <0.003mm)
☐ Inspect and clean servo drive cooling vents
☐ Check belt tension (spec: 8-10mm deflection under 5kg)
☐ Verify coolant system pH (spec: 8.5-9.5)
☐ Check air/oil mist lubricator for nozzle blockage

ANNUAL:
☐ Full ballscrew backlash measurement and adjustment (qualified tech required)
☐ Spindle bearing inspection — measure vibration with accelerometer
☐ Servo drive parameter backup
☐ Coolant system flush and refill (see SOP: Coolant System Flush)
☐ Electrical connection torque check (all terminal blocks)

LUBRICATION GUIDE:
Guideway lubrication: ISO VG 68 slideway oil, auto-lube system cycles every 30 min
Spindle bearing: Grease packed at factory, not field-serviceable
Ballscrew: ISO VG 68 oil via auto-lube
Gearbox (if equipped): ISO VG 220 gear oil, change annually

Part Numbers: Way Wiper Set X-axis: WW-X-001, Y-axis: WW-Y-001, Z-axis: WW-Z-001. Lube Oil: LO-VG68-20L. Coolant Filter: CF-10-MICRO.""",

        "Safety": """CNC MILLING MACHINE — SAFETY CHAPTER

MANDATORY SAFETY REQUIREMENTS:
This machine operates at spindle speeds up to 15,000 RPM and generates cutting forces up to 5,000N. Improper operation can result in serious injury or death.

PERSONAL PROTECTIVE EQUIPMENT (PPE) REQUIRED:
• Safety glasses with side shields (ANSI Z87.1 rated) — ALWAYS when machine is running
• Safety shoes (ASTM F2413) — ALWAYS in machine area
• Hearing protection (NRR 25+) when spindle speed >3000 RPM
• NO loose clothing, gloves, or jewelry when machine is operating
• NO gloves when handling rotating tools — entanglement hazard

LOCKOUT/TAGOUT (LOTO) — REQUIRED FOR:
All maintenance, tooling changes, chip clearing inside enclosure, and any work inside the machine enclosure.
Procedure: See SOP-001 (Lockout/Tagout Procedure)
Energy sources to isolate: Main electrical disconnect (480V 3-phase), Pneumatic supply ball valve

MACHINE INTERLOCKS — DO NOT BYPASS:
• Door interlock: Machine will NOT cycle with enclosure door open
• E-stop: Test monthly — machine must stop within 0.5 seconds
• Overtavel limits: Do not adjust without controls engineer approval
• Spindle speed governor: Do not override maximum RPM setting

CHIP REMOVAL SAFETY:
Never remove chips with bare hands — use brush or chip hook (P/N: CH-HOOK-001)
Use chip conveyor during long runs to prevent chip accumulation
Hot chips are a fire hazard — do not allow aluminum chips to contact coolant sumps with rags

EMERGENCY PROCEDURES:
Fire: Hit E-stop, activate pull station, evacuate. Do not use water on electrical fire.
Injury: Hit E-stop, call emergency services (911), do not move injured person.
Coolant spill: Contain with absorbent materials, do not allow to enter drains without treatment.""",
    },

    "CONV": {
        "Installation": """CONVEYOR SYSTEM — INSTALLATION CHAPTER

SECTION 1: MECHANICAL INSTALLATION
Conveyor frames are shipped in sections. Align frame sections using laser level — maximum misalignment 1mm per 3000mm of conveyor length. Bolt joints with M12 bolts torqued to 85 N·m. Level conveyor by adjusting leg height — use spirit level, maintain ±1mm per 1000mm.

DRIVE UNIT INSTALLATION: Mount drive motor and gearbox assembly to drive frame with M16 bolts (torque: 170 N·m). Align drive shaft with conveyor shaft — angular misalignment max 0.5°, parallel offset max 0.3mm. Install chain or belt drive per drive selection sheet.

SECTION 2: BELT INSTALLATION
Unroll belt adjacent to conveyor. Thread belt through conveyor from drive end to tail end. Join belt using mechanical splice or vulcanized splice (vulcanized preferred for continuous duty). Initial tension: belt should not sag more than 3% of conveyor center-to-center distance.

ELECTRICAL: 480V 3-phase to VFD (if variable speed). Run signal cables in separate conduit from power cables — minimum 300mm separation. Install E-stop pull cables along full conveyor length — cable must be accessible from any point.

PART NUMBERS: Frame Bolt Set: CB-M12-SET. Drive Chain: RC-60-CHAIN. Belt Splice Kit: BS-MECH-001.""",

        "Troubleshooting": """CONVEYOR SYSTEM — TROUBLESHOOTING CHAPTER

FAULT TREE: BELT NOT MOVING
Root → Drive motor running?
  No → Check VFD display for fault code
    OC (Overcurrent): Clear jam, check motor insulation resistance (spec: >1MΩ phase-ground)
    OT (Overtemperature): Check motor cooling, reduce load, check VFD cooling fan
    EF (Earth fault): Check motor winding to ground, check cable insulation
  Yes → Slip between drive pulley and belt?
    Yes → Check belt tension (should not slip under normal load)
         Check drive pulley lagging condition — replace if worn smooth (P/N: PL-LAG-001)
    No → Drive chain/belt broken?
      Check chain/belt between motor and conveyor drive shaft

SYMPTOM TABLE:
| Symptom | Cause | Action |
|---------|-------|--------|
| Belt tracking off right | Left-side tension too high | Adjust left tensioning screw, add 3 turns |
| Belt drifting off left | Right-side tension too high | Adjust right tensioning screw, add 3 turns |
| Belt slipping on drive | Tension too low or pulley worn | Increase tension or replace pulley lagging |
| Belt squealing | Dry belt running on dirty roller | Clean rollers, check for product debris |
| Excessive belt wear on edge | Idler misaligned | Check idler alignment with string line |
| Drive motor overheating | Overloaded or jammed | Check product load, inspect for jam |
| E-stop won't reset | Safety device still active | Inspect all pull cords and safety sensors |

BELT TENSION ADJUSTMENT PROCEDURE:
1. Stop conveyor and lockout/tagout.
2. Locate tail pulley take-up assembly (at non-drive end).
3. Measure current sag: belt should deflect 30-40mm under slight finger pressure at midspan.
4. Adjust take-up bolts equally on both sides — 2 turns = approximately 5mm tension change.
5. Re-run conveyor and check tracking — belt should stay centered within 10mm of frame.
6. If tracking issue persists, check that all idlers are square to the frame within 1mm.""",

        "Maintenance": """CONVEYOR SYSTEM — MAINTENANCE CHAPTER

DAILY INSPECTION:
☐ Visual inspection of belt surface for damage, tears, or splice condition
☐ Check belt tracking — centered within 10mm of frame centerline
☐ Check all E-stop pull cable tension — must not sag
☐ Listen for unusual bearing noise — investigate any grinding or squealing
☐ Check VFD display for fault codes or warning indicators
☐ Inspect product guide rails for wear or misalignment

WEEKLY:
☐ Lubricate all roller bearings (grease per manufacturer spec, P/N: GR-NLGI2-001)
☐ Check drive chain tension and lubrication (chain should deflect 6-8mm at midspan)
☐ Inspect belt splice for separation or wear
☐ Test all safety devices: pull cords, photo eyes, limit switches
☐ Clean conveyor frame of product debris and dust
☐ Check gearbox oil level (sight glass on gearbox end)

MONTHLY:
☐ Measure belt thickness at 5 points — replace belt if <80% of original thickness
☐ Check all roller alignment with string line
☐ Measure motor current and compare to nameplate
☐ Inspect belt for edge cracking or delamination
☐ Check all mounting bolt torques

BELT REPLACEMENT CRITERIA:
Replace belt when: longitudinal cracks >25mm, transverse cracks spanning full belt width, splice repeatedly failing, belt thickness <80% of original, surface wear causing product slippage.

Part Numbers: Drive Pulley Lagging: PL-LAG-001. Bearing Grease: GR-NLGI2-001. Belt Splice Kit: BS-MECH-001. Take-up Bolt Set: TU-BOLT-SET.""",

        "Safety": """CONVEYOR SYSTEM — SAFETY CHAPTER

HAZARD IDENTIFICATION:
Pinch points exist at ALL locations where belt wraps around pulleys. These are SEVERE ENTANGLEMENT HAZARDS. Guards must be in place at all times during operation.

REQUIRED GUARDING:
• Drive pulley guard: steel guard covering full belt-wrap zone, including sides
• Take-up pulley guard: covers take-up and tail pulley
• Nip point guards at all intermediate drive points
• Underguard where personnel can access belt underside

E-STOP REQUIREMENTS:
• Pull cord E-stops must be accessible from any point along conveyor — max 3m spacing
• Test all E-stops weekly — document test results
• E-stop must stop belt within 2 seconds from full speed
• E-stop must be manually reset — must NOT self-reset

LOTO PROCEDURE FOR CONVEYOR MAINTENANCE:
Energy sources: Motor disconnect switch, pneumatic supply (if equipped)
1. Notify affected personnel, clear personnel from conveyor
2. Open main disconnect switch, apply personal lock and tag
3. Close pneumatic supply valve, bleed residual pressure
4. Test start button — belt must not move
5. Proceed with maintenance

NEVER: Ride on conveyor. Reach into running conveyor. Remove guards without LOTO. Bypass E-stop or safety devices.""",
    },

    "PRESS": {
        "Troubleshooting": """HYDRAULIC PRESS — TROUBLESHOOTING CHAPTER

FAULT TREE: PRESS WON'T DEVELOP FULL TONNAGE
Root → Hydraulic pressure gauge reading?
  <80% of setpoint:
    Is pump running?
      No → Check pump motor starter, check overload relay, check motor
      Yes → Is pressure relief valve chattering?
        Yes → Relief valve set too low or stuck open — adjust to 3000 PSI, replace if stuck
        No → Internal system leak — perform cylinder seal test
  80-95% of setpoint:
    Check cylinder packing condition (P/N: CYL-SEAL-150)
    Check pressure compensator on pump
    Verify all shut-off valves are fully open

SYMPTOM TABLE:
| Symptom | Cause | Action |
|---------|-------|--------|
| Slow slide advance | Low system pressure | Check pump output, check filter |
| Press won't hold tonnage | Cylinder seal leak | Replace cylinder packing |
| Excessive noise from pump | Cavitation - low fluid | Check fluid level, check strainer |
| Oil overheating | Cooler failure or excessive cycling | Check cooler, reduce cycle rate |
| Slide drifts down when stopped | Counterbalance valve leaking | Service or replace counterbalance valve |
| Die protection fault | Sensor or mispart | Check sensor, check part positioning |

CYLINDER SEAL REPLACEMENT (P/N: CYL-SEAL-150):
CRITICAL: This is a high-pressure hydraulic system. Follow LOTO strictly.
Hydraulic pressure at full tonnage: up to 3,000 PSI. Even after shutdown, trapped pressure can exist.
1. LOTO — isolate electrical and hydraulic pressure. Verify pressure gauge reads 0 PSI.
2. Install press ram blocking device before working under slide.
3. Disconnect hydraulic lines from cylinder — use caution, residual fluid under pressure.
4. Remove cylinder end cap (8× M24 bolts, 36mm socket, torque: 850 N·m).
5. Remove piston assembly, noting orientation.
6. Replace all seals from kit CYL-SEAL-150 — clean all surfaces before reassembly.
7. Reassemble, apply thread locker to cap bolts.
8. Reconnect hydraulic lines, bleed air from cylinder by cracking bleed fitting.
9. Test at 50%, 75%, then 100% rated tonnage before production.""",

        "Maintenance": """HYDRAULIC PRESS — MAINTENANCE CHAPTER

HYDRAULIC SYSTEM MAINTENANCE:
The hydraulic system is the heart of the press. Fluid cleanliness is critical — target ISO cleanliness code 16/14/11.

DAILY:
☐ Check hydraulic fluid level (tank sight glass) — top up with approved fluid if below MIN
☐ Check hydraulic fluid temperature — should not exceed 60°C during operation
☐ Inspect for external leaks (hoses, fittings, cylinder, valves)
☐ Check die protection sensors for proper operation
☐ Verify E-stop and two-hand control operation before production

WEEKLY:
☐ Check hydraulic filter differential pressure indicator — replace if red (P/N: HF-10-MICRO)
☐ Inspect all hydraulic hoses for cracking, abrasion, or bulging
☐ Check counterbalance valve operation — slide should hold position when stopped
☐ Verify pressure relief valve setting (use calibrated gauge — do not adjust without engineer approval)
☐ Lubricate slide guides (P/N: GR-NLGI2-001)

MONTHLY:
☐ Take hydraulic fluid sample for particle count analysis — target ISO 16/14/11
☐ Inspect cylinder packing for weeping (acceptable: <1 drop/10 cycles)
☐ Check all hydraulic fittings for torque — re-torque to spec if any loose
☐ Test tonnage output with load cell (compare to rated tonnage)

ANNUAL:
☐ Full hydraulic fluid replacement (see SOP: Hydraulic Fluid Replacement)
☐ Pump performance test — flow and pressure
☐ All valve servicing and seal replacement
☐ Full electrical safety inspection

Part Numbers: Hydraulic Filter: HF-10-MICRO. Cylinder Seal Kit: CYL-SEAL-150. Slide Lube Grease: GR-NLGI2-001.""",

        "Installation": """HYDRAULIC PRESS — INSTALLATION CHAPTER

FOUNDATION REQUIREMENTS: Hydraulic presses generate significant dynamic forces. Consult structural engineer before installation. Minimum anchor bolt depth: 400mm. Use vibration-isolating mounts for installations near precision equipment.

HYDRAULIC SYSTEM COMMISSIONING:
1. Fill hydraulic tank with clean, filtered hydraulic fluid (ISO VG 46 or 68 per specification) through 10-micron filter cart.
2. Verify all hydraulic connections are tight before pressurizing.
3. Jog pump to prime — do not run dry.
4. Bleed all cylinders of air by slowly cycling at low pressure.
5. Set relief valve pressure: 10% above maximum required system pressure.
6. Run system for 30 minutes at no load, check fluid temperature and filter DP.

Part Numbers: Hydraulic Filter: HF-10-MICRO. Tank Breather: TB-10-MICRO. Fill Filter Cart: FC-10-PORT.""",

        "Safety": """HYDRAULIC PRESS — SAFETY CHAPTER

DANGER — HIGH PRESSURE HYDRAULIC SYSTEM:
System operating pressure: up to 3,000 PSI. Hydraulic fluid injection injuries (even minor skin puncture from hydraulic fluid) are medical emergencies — seek immediate medical attention.

NEVER: Work under the slide without blocking device installed. Work on hydraulic system under pressure. Use incorrect fluid type (can damage seals). Exceed rated tonnage.

LOTO ENERGY SOURCES:
1. Main electrical disconnect (480V 3-phase motor)
2. Hydraulic pressure — must be bled to 0 PSI, verify on gauge
3. Pneumatic supply (if equipped)
4. Stored energy in accumulators — follow accumulator bleed procedure

BLOCKING THE SLIDE:
Install press-specific ram block (P/N: RB-150T) before working under slide. Never use improvised supports. Rated capacity: 200T. DO NOT exceed.

TWO-HAND CONTROL:
Both operator buttons must be held simultaneously for press to cycle. Never tie down, tape, or otherwise disable two-hand control. Inspect daily for proper spring return.""",
    },

    "PUMP": {
        "Troubleshooting": """CENTRIFUGAL PUMP — TROUBLESHOOTING CHAPTER

FAULT TREE: PUMP NOT DELIVERING RATED FLOW
Root → Is pump running?
  No → Check motor starter, check overload relay
  Yes → Suction strainer clogged?
    Check differential pressure across strainer — replace if DP >0.3 bar (P/N: STR-4IN-SS)
    Is air entrained in suction?
      Yes → Check suction pipe for air leaks (flanges, valve stems, pipe joints)
           Verify suction head is adequate (NPSH available >NPSH required)
      No → Is impeller worn?
        Check clearance between impeller and wear ring — max 0.5mm (new: 0.2mm)
        If clearance excessive, replace wear rings (P/N: WR-CM5-001)

SYMPTOM TABLE:
| Symptom | Cause | Action |
|---------|-------|--------|
| Excessive noise/vibration | Cavitation | Check NPSH, check strainer |
| Pump runs, no flow | Wrong rotation, air locked | Check rotation direction, vent pump |
| Flow low | Wear ring clearance large | Measure clearance, replace wear rings |
| Seal leaking | Seal face wear | Replace mechanical seal per SOP |
| Motor overheating | Overloaded (high SG fluid) | Check fluid specific gravity, reduce speed |
| Bearing noise | Lubrication failure | Regrease or replace bearings |

MECHANICAL SEAL REPLACEMENT PROCEDURE:
Seal Part Number: MS-CM5-001
WARNING: Isolate suction and discharge valves. Drain pump casing.
1. LOTO — electrical disconnect, verify motor cannot start.
2. Close and lock suction valve, close discharge valve.
3. Open drain plug on pump casing, collect fluid.
4. Disconnect coupling between motor and pump shaft.
5. Remove pump back cover (4× M16 bolts).
6. Slide shaft out carefully — note orientation of all components.
7. Remove old seal stationary seat from casing (may require seal puller).
8. Clean seal housing bore — must be clean and burr-free.
9. Install new stationary seat dry — do not use grease on seal faces.
10. Install new rotary seal assembly on shaft — use soap solution to ease over shaft.
11. Reassemble in reverse order. Torque coupling bolts: 45 N·m.
12. Open isolation valves slowly. Run pump and check for leaks at seal.
Expected seal life: 12-18 months in clean coolant service. Replace proactively at 12 months.""",

        "Maintenance": """CENTRIFUGAL PUMP — MAINTENANCE CHAPTER

DAILY:
☐ Check mechanical seal for weeping — more than 1 drop/minute requires attention
☐ Check pump bearing temperature (IR thermometer) — max 75°C (Alarm at 80°C)
☐ Listen for cavitation noise (rattling or grinding sound)
☐ Verify flow meter reading is within ±10% of setpoint
☐ Check motor current draw — compare to nameplate

MONTHLY:
☐ Grease bearings if applicable (P/N: GR-NLGI2-001) — do NOT overgrease
☐ Check shaft alignment with dial indicator — max 0.05mm TIR
☐ Inspect suction strainer — replace if blocked (P/N: STR-4IN-SS)
☐ Verify pressure at suction and discharge, calculate differential head
☐ Check impeller clearance (wear ring gap) — max 0.5mm

ANNUAL:
☐ Full pump teardown inspection
☐ Impeller inspection — check for cavitation pitting, replace if >20% erosion
☐ Wear ring replacement (P/N: WR-CM5-001)
☐ Mechanical seal replacement (P/N: MS-CM5-001) — proactive replacement
☐ Motor bearing replacement (P/N: BRG-6205-2RS)
☐ Coupling spider replacement

Part Numbers: Mechanical Seal: MS-CM5-001. Wear Ring: WR-CM5-001. Suction Strainer: STR-4IN-SS. Motor Bearing: BRG-6205-2RS.""",

        "Installation": """CENTRIFUGAL PUMP — INSTALLATION CHAPTER

ALIGNMENT IS CRITICAL: Misalignment is the #1 cause of premature bearing and seal failure. Never operate with angular misalignment >0.1° or parallel offset >0.05mm.

PIPING INSTALLATION:
Suction pipe: minimum 4× pipe diameter straight run before pump inlet. Support suction pipe independently — do not allow pipe weight to load pump casing. Install eccentric reducer on suction — flat side UP to avoid air pocket.

DISCHARGE: Install check valve and isolation valve on discharge. Ensure discharge piping is supported to avoid thermal expansion loads on pump casing.

BASE PLATE GROUTING: After alignment, grout base plate with non-shrink grout. Allow 48 hours cure before full speed operation. Recheck alignment after grouting.

STARTUP CHECKLIST:
☐ Rotation check: momentarily jog motor, verify rotation arrow on pump casing matches
☐ Pump primed (casing full of fluid, no air)
☐ Suction valve open, discharge valve partially open
☐ All guards installed
☐ Start pump, slowly open discharge valve while monitoring current

Part Numbers: Alignment Tool Kit: ALN-LASER-001. Grout: NG-50-BAG.""",

        "Safety": """CENTRIFUGAL PUMP — SAFETY CHAPTER

CHEMICAL HAZARDS: This pump may handle coolants, hydraulic fluids, solvents, or process chemicals. Know the SDS for every fluid handled. Wear appropriate PPE for the specific fluid.

SEAL FAILURE EMERGENCY: If mechanical seal fails catastrophically, fluid may spray at pressure. Do not approach without appropriate PPE. Shut down pump from E-stop panel, then isolate valves.

HIGH TEMPERATURE FLUIDS: Allow pump and fluid to cool to <40°C before maintenance if system handles hot fluids.

LOTO ENERGY SOURCES:
1. Motor electrical disconnect
2. Suction isolation valve (lock in closed position)
3. Discharge isolation valve (lock in closed position)
4. Drain casing before opening pump

Permit required: Confined space if pump is in a pit. Hot work permit if welding near pump.""",
    },

    "PLC": {
        "Troubleshooting": """PLC CONTROL PANEL — TROUBLESHOOTING CHAPTER

FAULT TREE: PLC IN FAULT MODE
Root → Check processor status LED:
  Green flashing: Program running (normal)
  Red solid: Major fault — check fault log (GSV instruction or Logix Designer)
  Red flashing: Minor fault — check fault log
  Amber: Unknown state or power-up test

MAJOR FAULTS — COMMON CAUSES AND RECOVERY:
Type 4 (I/O Fault):
  Check I/O tree in PLC software — faulted modules shown in red
  Verify I/O module is seated properly in chassis
  Check module status LED (green=OK, red=fault, flashing=comm fault)
  If network I/O: check EtherNet switch connection and IP configuration

Type 6 (Program Fault):
  DO NOT clear without backing up current program
  Connect with Logix Designer, read fault description
  Common cause: divide-by-zero in math instruction, invalid indirect address
  Fix root cause in program before clearing fault

SYMPTOM TABLE:
| Symptom | Cause | Action |
|---------|-------|--------|
| Output not activating | PLC fault, output faulted | Check fault log, check I/O status |
| Intermittent inputs | Loose terminal, noise | Check terminal torque, check cable shielding |
| Program not downloading | Controller mode wrong | Switch to Program mode, then download |
| HMI lost communication | Ethernet issue | Check cable, ping PLC IP from HMI |
| Clock wrong after power outage | Battery dead | Replace PLC battery (P/N: BATT-PLC-001) |

PLC BATTERY REPLACEMENT (P/N: BATT-PLC-001):
Allen-Bradley ControlLogix platforms retain program in non-volatile flash — battery only maintains real-time clock.
1. With PLC RUNNING (do not power down), open front panel.
2. Locate battery module on processor face.
3. Note: program is in flash, battery removal will NOT lose program.
4. Disconnect battery connector, remove battery.
5. Insert new battery (P/N: BATT-PLC-001), connect connector.
6. Verify clock is correct in controller properties.
Schedule: Replace battery every 3 years regardless of charge indicator.""",

        "Maintenance": """PLC CONTROL PANEL — MAINTENANCE CHAPTER

MONTHLY:
☐ Check all terminal block connections for corrosion or looseness (torque per spec: 0.5-0.8 N·m for 2.5mm² terminals)
☐ Clean panel interior with dry compressed air (ESD-safe)
☐ Verify all cable dressing is intact — no rubbing on sharp edges
☐ Check panel cooling fan operation — clean fan filter if applicable
☐ Verify UPS battery charge indicator

QUARTERLY:
☐ Back up PLC program to secure network share per SOP (PLC Backup and Restore)
☐ Test UPS by simulating power loss — verify controlled shutdown
☐ Check all indicator light operation
☐ Verify E-stop circuit and safety relay operation with test procedure
☐ Check all ground connections — measure panel ground resistance (<1Ω)

ANNUAL:
☐ Full thermographic inspection of panel under load (qualified electrician)
☐ PLC battery replacement (P/N: BATT-PLC-001) — every 3 years or per indicator
☐ All cable insulation resistance testing
☐ Verify all I/O calibration where applicable

PROGRAM VERSION CONTROL:
Every program change must be:
1. Documented in program change log
2. Backed up before and after change
3. Tested in offline simulation if possible
4. Version-tagged in program file name: [Machine]_[Date]_v[X].ACD

Part Numbers: PLC Battery: BATT-PLC-001. Panel Fuse Set: FUSE-PLC-SET. Terminal Ferrule Kit: FERR-2.5-SET.""",

        "Installation": """PLC CONTROL PANEL — INSTALLATION CHAPTER

PANEL LOCATION REQUIREMENTS:
Temperature: 0-55°C (32-131°F). Humidity: 5-95% non-condensing. Vibration: max 0.5G. Keep away from motors, transformers, and VFDs — minimum 1m if possible.

GROUNDING: Single-point grounding is critical. Connect panel ground bus to building structural ground — measured resistance <1Ω. Separate signal ground from power ground where possible.

CABLE INSTALLATION:
Separate power and signal cables — run in separate conduit, minimum 300mm separation. I/O signal cables must be shielded — ground shield at panel end only (not field end).

NETWORK: Industrial Ethernet cabling (Cat5e or better, shielded preferred). Use managed switches with QoS enabled for time-sensitive communications.""",

        "Safety": """PLC CONTROL PANEL — SAFETY CHAPTER

ELECTRICAL HAZARDS — PANEL CONTAINS LETHAL VOLTAGES:
480V 3-phase and 120V AC present inside panel. Only qualified electricians may work inside energized panel.

LOTO PROCEDURE FOR PANEL MAINTENANCE:
1. Identify all energy sources: main breaker, control transformer, UPS
2. Open and lock main panel disconnect
3. Open and lock all individual branch breakers
4. Discharge UPS: follow UPS manufacturer's procedure
5. Test with meter: verify 0V at all accessible terminals
6. Apply lock and danger tag

SAFETY PROGRAM REQUIREMENTS:
Any change to safety-related PLC code (E-stop, light curtain, safety relay logic) must be:
- Reviewed and approved by safety engineer
- Tested with full safety functional test before production restart
- Documented in safety change record

DO NOT: Bypass safety outputs. Override safety relay faults without investigation. Make program changes during production.""",
    },
}

SOP_CONTENT = [
    {
        "sop_id": "SOP-001",
        "title": "Lockout/Tagout (LOTO) Procedure",
        "category": "Safety",
        "estimated_duration_min": 30,
        "safety_critical": True,
        "content": """STANDARD OPERATING PROCEDURE: LOCKOUT/TAGOUT (LOTO)
SOP-001 | Revision 3 | Safety-Critical Procedure
Compliance: OSHA 29 CFR 1910.147 — The Control of Hazardous Energy

PURPOSE: Protect personnel from unexpected energization or release of stored energy during maintenance.

REQUIRED TOOLS AND MATERIALS:
• Personal padlock (keyed unique, only one key)
• Personal danger tag (pre-filled with your name and date)
• Lockout hasp (for multiple lock applications)
• Voltage tester / multimeter
• Hydraulic pressure gauge (for hydraulic systems)

ESTIMATED TIME: 15-30 minutes (depending on energy source count)

PROCEDURE:

STEP 1 — NOTIFY AFFECTED PERSONNEL
Inform all operators, supervisors, and affected personnel that equipment will be locked out. Ensure no personnel are in or near the equipment.

STEP 2 — IDENTIFY ALL ENERGY SOURCES
Review the equipment's LOTO map (posted on equipment). Identify: electrical (all voltages), pneumatic, hydraulic, mechanical (gravity/springs), thermal (steam/hot fluids), chemical.

STEP 3 — INITIATE CONTROLLED SHUTDOWN
Follow the normal machine shutdown procedure. Do not attempt to lock out while machine is in motion or under load.

STEP 4 — ISOLATE ENERGY SOURCES
For each energy source:
- ELECTRICAL: Open main disconnect switch to OFF position. If the disconnect does not have a lockout provision, contact electrical department immediately — do not proceed.
- PNEUMATIC: Close and lock supply valve, open bleed valve to exhaust trapped pressure. Verify gauge reads 0 PSI.
- HYDRAULIC: Close and lock hydraulic supply valve, actuate controls to bleed pressure. Verify gauge reads 0 PSI.
- MECHANICAL: Install mechanical blocking devices (ram blocks, gravity stops). Never rely on brakes as sole isolation.

STEP 5 — APPLY PERSONAL LOCK AND TAG
Apply YOUR personal padlock to each isolation point. Apply YOUR personal danger tag to each lock. Only YOU may remove your own lock.

STEP 6 — VERIFY ZERO ENERGY STATE
- ELECTRICAL: Test with calibrated voltage meter at equipment terminals — must read 0V.
- PNEUMATIC: Actuate controls — no movement, gauge reads 0.
- HYDRAULIC: Actuate controls — no movement, gauge reads 0.
- MECHANICAL: Attempt to move blocked component — must not move.

WARNING: Pushing the start button or activating machine controls is NOT sufficient verification — always use instrumentation.

STEP 7 — PROCEED WITH MAINTENANCE
Work may now proceed safely.

LOCKOUT REMOVAL:
1. Remove all tools and materials from equipment.
2. Ensure all personnel are clear of equipment.
3. Remove YOUR lock and tag from each isolation point.
4. Notify affected personnel before restoring energy.
5. Restore energy sources in reverse order of isolation.
6. Document lockout completion in maintenance log.

MULTIPLE WORKER LOTO: Each worker applies their OWN personal lock to every isolation point using a hasp. NEVER share a lock. Equipment cannot be energized until ALL locks are removed.""",
    },
    {
        "sop_id": "SOP-002",
        "title": "Conveyor Belt Tension Adjustment",
        "category": "Mechanical",
        "estimated_duration_min": 45,
        "safety_critical": False,
        "content": """STANDARD OPERATING PROCEDURE: CONVEYOR BELT TENSION ADJUSTMENT
SOP-002 | Revision 2

PURPOSE: Correctly tension conveyor belts to prevent slipping, tracking issues, and premature belt wear.

REQUIRED TOOLS:
• Tape measure
• Torque wrench (0-100 N·m)
• Spirit level
• Chalk line
• PPE: safety glasses, safety shoes

ESTIMATED TIME: 30-45 minutes

SAFETY WARNING: Perform LOTO (SOP-001) before adjusting take-up assembly.

PROCEDURE:

STEP 1 — LOTO THE CONVEYOR
Follow SOP-001. Energy sources: motor disconnect, pneumatic supply.

STEP 2 — MEASURE CURRENT BELT SAG
At the midpoint between head and tail pulleys, apply slight finger pressure. Measure belt deflection. Target: 25-40mm for standard duty conveyors. If sag >40mm: belt needs tensioning. If sag <20mm: over-tensioned.

STEP 3 — LOCATE TAKE-UP ASSEMBLY
At the tail (non-drive) end, locate the take-up assembly. Two adjusting bolts, one on each side.

STEP 4 — ADJUST TENSION
Adjust both sides EQUALLY to maintain belt tracking. Tighten take-up bolts clockwise to increase tension. Rule of thumb: 1 full turn = approximately 3-4mm tension change. Adjust in 1-turn increments, checking after each adjustment.

STEP 5 — VERIFY BELT TRACKING
After tensioning, restore power and run conveyor unloaded. Observe belt tracking from a safe position (never lean over conveyor). Belt should run centered within 10mm of frame centerline. If belt tracks off-center: see tracking adjustment procedure.

STEP 6 — VERIFY UNDER LOAD
Run conveyor with normal product load. Check belt is not slipping on drive pulley (no squealing, smoke, or belt heat). Measure motor current — should match spec within ±10%.

STEP 7 — DOCUMENT
Record in maintenance log: date, tension adjustment made (number of turns), measured sag before and after.""",
    },
    {
        "sop_id": "SOP-003",
        "title": "Hydraulic Fluid Replacement",
        "category": "Hydraulic",
        "estimated_duration_min": 180,
        "safety_critical": True,
        "content": """STANDARD OPERATING PROCEDURE: HYDRAULIC FLUID REPLACEMENT
SOP-003 | Revision 1

PURPOSE: Safely drain and refill hydraulic systems to maintain fluid cleanliness and system health.

REQUIRED TOOLS:
• Filter cart with 10-micron element (P/N: FC-10-PORT)
• Clean hydraulic fluid (approved grade per machine spec)
• Fluid sample bottle and lab form
• Waste oil containers (properly labeled)
• Funnel with 10-micron inline filter
• Torque wrench
• Absorbent pads and containment boom
• PPE: chemical splash goggles, nitrile gloves, chemical-resistant apron

ESTIMATED TIME: 3-4 hours

SAFETY WARNINGS:
- Hydraulic fluid is a skin and eye irritant. Wear full PPE.
- Fluid may be HOT — allow system to cool to <40°C before draining.
- LOTO required — system must be de-energized and pressure bled to 0 PSI.
- Hydraulic fluid is an environmental hazard — capture all waste fluid.

PROCEDURE:

STEP 1 — PREPARATION
Obtain correct hydraulic fluid grade from fluid specification plate on machine. Ensure environmental containment is in place (drip trays, absorbent pads). Label waste containers.

STEP 2 — COOL AND DEPRESSURIZE SYSTEM
Run system for 5 minutes to suspend contaminants, then allow to cool to <40°C. Perform LOTO (SOP-001). Actuate all hydraulic controls to bleed pressure. Verify pressure gauge reads 0 PSI.

STEP 3 — TAKE FLUID SAMPLE (BEFORE DRAIN)
Take a fluid sample from the return line sample port before draining. Label with: machine ID, date, fluid type, hours since last change. Send to fluid analysis lab.

STEP 4 — DRAIN RESERVOIR
Place waste container under drain plug. Remove drain plug (use appropriate wrench). Allow to drain completely (15-20 minutes for large systems). Replace drain plug with new copper crush washer.

STEP 5 — CLEAN RESERVOIR INTERIOR
Wipe interior of reservoir with clean, lint-free rags. Remove all sludge from bottom. Inspect for signs of water contamination (milky fluid, sludge).

STEP 6 — REPLACE FILTER ELEMENTS
Replace ALL return line filters and case drain filters — part numbers on filter housings. Do not reuse filter elements.

STEP 7 — REFILL WITH CLEAN FLUID
Fill through 10-micron filter cart — never pour directly without filtration. Fill to midpoint of sight glass. Do not overfill.

STEP 8 — RESTART AND BLEED
Start pump with system unloaded. Slowly cycle all actuators to bleed air. Check all connections for leaks. Operate for 30 minutes, recheck fluid level.

STEP 9 — TAKE POST-FILL SAMPLE
Take fluid sample 2 hours after restart. Send to lab. Target cleanliness: ISO 16/14/11.""",
    },
    {
        "sop_id": "SOP-004",
        "title": "PLC Backup and Restore",
        "category": "Controls",
        "estimated_duration_min": 30,
        "safety_critical": False,
        "content": """STANDARD OPERATING PROCEDURE: PLC BACKUP AND RESTORE
SOP-004 | Revision 2

PURPOSE: Maintain current backup of all PLC programs, tag databases, and configuration.

REQUIRED TOOLS:
• Laptop with Studio 5000 Logix Designer (Allen-Bradley) or TIA Portal (Siemens)
• Network connection to PLC
• Secure network backup location (not local PC)
• USB drive (backup only, not restore)

ESTIMATED TIME: 20-30 minutes per PLC

BACKUP PROCEDURE (Monthly minimum, also before any program change):

STEP 1 — CONNECT TO CONTROLLER
Launch Logix Designer. File → Open → Go Online → select controller from browser. Verify "ONLINE" status in bottom bar. Compare program: Controller → Upload → compare checksums.

STEP 2 — UPLOAD CURRENT PROGRAM
Project → Upload from Controller. Save file with naming convention: [MachineName]_[YYYYMMDD]_v[VersionNum].ACD

STEP 3 — EXPORT TAG DATABASE
Tools → Export Tags → select All Tags → save as .CSV with same date naming.

STEP 4 — COPY TO NETWORK SHARE
Copy .ACD file and .CSV to: \\server\plcbackups\[MachineName]\. Retain minimum 3 versions. Verify file size matches (not 0 bytes).

STEP 5 — DOCUMENT
Log in maintenance system: PLC backup completed, file name, checksum (right-click file → Properties → Details).

RESTORE PROCEDURE:
CAUTION: Program restore will OVERWRITE the current running program. Confirm with engineer before proceeding.

STEP 1 — Confirm correct backup file version with engineering.
STEP 2 — Put controller in Program mode: Controller → Properties → Mode → Program.
STEP 3 — File → Open → select backup .ACD file.
STEP 4 — Controller → Download → accept warning dialog.
STEP 5 — Verify download successful, no errors in output window.
STEP 6 — Switch controller to Run mode.
STEP 7 — Test all I/O and safety functions before releasing to production.""",
    },
    {
        "sop_id": "SOP-005",
        "title": "Motor Bearing Replacement",
        "category": "Mechanical",
        "estimated_duration_min": 120,
        "safety_critical": True,
        "content": """STANDARD OPERATING PROCEDURE: MOTOR BEARING REPLACEMENT
SOP-005 | Revision 1

PURPOSE: Replace failed or worn motor bearings to prevent motor failure and downtime.

REQUIRED TOOLS:
• Bearing puller (mechanical or hydraulic)
• Bearing press or arbor press
• Induction bearing heater (P/N: BH-120-IND)
• Dial indicator and magnetic base
• Torque wrench
• Micrometer (0-100mm)
• PPE: safety glasses, heat-resistant gloves, safety shoes
• Clean assembly table and lint-free rags

ESTIMATED TIME: 2-4 hours (depending on motor frame size)

SAFETY:
Perform LOTO (SOP-001). Heated bearings reach 80-120°C — use insulated gloves.

PROCEDURE:

STEP 1 — IDENTIFY BEARING SPECIFICATIONS
Read motor nameplate for frame size. Look up bearing numbers in motor manual (typically stamped on bearing outer race). Common: 6205-2RS, 6309-2RS, 6206-ZZ.

STEP 2 — DISASSEMBLE MOTOR
Disconnect motor leads — mark lead connections before removal. Remove coupling or pulley using puller. Remove end bells (typically 4 bolts each end). Mark orientation of end bells before removal.

STEP 3 — EXTRACT BEARINGS
Use bearing puller to extract bearings from shaft. If bearings are seized: apply penetrating oil, heat shaft gently with heat gun (not torch). Record bearing condition: overheating marks, cage damage, spalling, contamination.

STEP 4 — INSPECT SHAFT
Check shaft journal diameter with micrometer (compare to bearing bore — should be interference fit, typically +0.010 to +0.020mm). Check for corrosion, pitting, or wear. Polish with crocus cloth if minor corrosion present.

STEP 5 — INSTALL NEW BEARINGS
Heat bearing to 80-100°C using induction heater (never torch). Install on shaft while hot — drive evenly using press or bearing installer tube against INNER race only. Allow to cool completely before proceeding.

STEP 6 — REASSEMBLE MOTOR
Reassemble in reverse order. Pack grease chamber 1/3 full with grease (P/N: GR-NLGI2-001) — do not overfill. Torque end bell bolts per motor manufacturer spec.

STEP 7 — ALIGNMENT AND TEST
Reinstall coupling/pulley. Perform shaft alignment check. Run motor unloaded for 10 minutes, check bearing temperature with IR thermometer (max 70°C rise above ambient).""",
    },
    {
        "sop_id": "SOP-006",
        "title": "Pump Seal Inspection",
        "category": "Mechanical",
        "estimated_duration_min": 60,
        "safety_critical": False,
        "content": """STANDARD OPERATING PROCEDURE: PUMP SEAL INSPECTION AND ASSESSMENT
SOP-006 | Revision 1

PURPOSE: Assess mechanical seal condition and determine if replacement is required.

REQUIRED TOOLS:
• Flashlight
• Permanent marker
• Measuring tape or ruler
• Collection container (100mL)
• PPE: safety glasses, chemical-resistant gloves (per fluid SDS)

ESTIMATED TIME: 30-60 minutes

PROCEDURE:

STEP 1 — SAFETY REVIEW
Review SDS for the fluid being pumped. Wear appropriate PPE for that specific fluid. If fluid is hot (>60°C), allow to cool before inspection.

STEP 2 — VISUAL INSPECTION WHILE RUNNING
Observe seal area (gland plate/stuffing box). Normal leakage: mechanical seals are designed to have minimal leakage of 1-5 drops per minute (film lubrication). Abnormal signs requiring immediate action: steady drip stream, spray, discoloration around seal (indicates flush failure), white salt deposits (water evaporation), rust or corrosion.

STEP 3 — LEAKAGE MEASUREMENT
Place collection container under seal area for exactly 10 minutes. Measure collected volume. Less than 2mL per 10 minutes: acceptable. 2-10mL per 10 minutes: monitor weekly, plan replacement within 30 days. Greater than 10mL per 10 minutes: replace seal within 72 hours. Spraying or steady stream: shut down immediately, replace seal.

STEP 4 — SEAL FLUSH INSPECTION
Check seal flush line flow (if equipped). Flush should be clean fluid flowing to the seal face. Check flush pressure gauge (should be 15-20 PSI above stuffing box pressure). Clear any blockage in flush line.

STEP 5 — DOCUMENT AND SCHEDULE
Record: date, leakage rate (mL/10 min), visual condition, flush status. If replacement required: create work order referencing SOP for seal replacement. Schedule during next planned maintenance window unless emergency.""",
    },
    {
        "sop_id": "SOP-007",
        "title": "Emergency Stop Response Protocol",
        "category": "Safety",
        "estimated_duration_min": 15,
        "safety_critical": True,
        "content": """STANDARD OPERATING PROCEDURE: EMERGENCY STOP RESPONSE PROTOCOL
SOP-007 | Revision 3 | Safety-Critical

PURPOSE: Ensure safe, systematic response to unplanned emergency stop events.

IMPORTANT: An E-stop event indicates a safety or equipment fault. NEVER reset an E-stop without investigating the cause.

REQUIRED TOOLS: None — response procedure only

ESTIMATED TIME: 15 minutes minimum (before production restart)

IMMEDIATE RESPONSE (First 60 seconds):

STEP 1 — SECURE THE AREA
Stay calm. Ensure all personnel are safe and accounted for. If injury occurred: call emergency services immediately (911). Do not move injured personnel unless they are in immediate danger.

STEP 2 — DO NOT IMMEDIATELY RESET
RESIST the urge to immediately push the reset button. The E-stop activated for a reason.

STEP 3 — IDENTIFY THE TRIGGER
Check which E-stop device activated (machines show this in PLC diagnostics or HMI alarm page). Categories: Personnel-initiated (operator hit E-stop), Automatic (machine detected fault condition), Unknown (investigate before reset).

INVESTIGATION PHASE (Before Reset):

STEP 4 — INSPECT FOR HAZARDS
Walk the affected equipment area. Look for: personnel in hazard zone, jammed product or tooling, visible damage to equipment, fluid leaks, smoke or burning smell, tools or materials in unexpected locations.

STEP 5 — IDENTIFY AND DOCUMENT THE CAUSE
Use HMI or PLC diagnostics to identify alarm codes. Document in the maintenance log: exact time of E-stop, what alarm or device triggered it, what was happening in the process at the time.

STEP 6 — CORRECT THE CAUSE
Address the root cause before reset. If cause is not identified: escalate to L2 technician or engineer before restarting.

RESET PROCEDURE:
1. Ensure all personnel are clear of all hazard zones.
2. Verbally announce restart: "Restarting [machine name], stand clear."
3. Reset E-stop device: for pull cord — push cord up and twist. For mushroom button — twist and release.
4. Reset alarm via HMI or reset button per machine-specific procedure.
5. Restart machine and observe for first 2 minutes.
6. Document restart in log: cause identified, corrective action taken.""",
    },
    {
        "sop_id": "SOP-008",
        "title": "Machine Startup and Shutdown Sequence",
        "category": "Operations",
        "estimated_duration_min": 20,
        "safety_critical": False,
        "content": """STANDARD OPERATING PROCEDURE: MACHINE STARTUP AND SHUTDOWN SEQUENCE
SOP-008 | Revision 2

PURPOSE: Ensure correct startup and shutdown sequencing for all production machines.

ESTIMATED TIME: 15-20 minutes for startup, 10 minutes for shutdown

STARTUP PROCEDURE:

STEP 1 — PRE-START INSPECTION (5 minutes)
Visually inspect the equipment: No visible damage, Guards in place, Coolant/oil levels correct, No tools or materials left on or in machine, E-stop buttons pulled out (ready), Area is clear of personnel.

STEP 2 — POWER-ON SEQUENCE
Main disconnect ON → Control power ON → Wait for PLC to boot (typically 30-60 seconds) → Acknowledge any startup alarms on HMI.

STEP 3 — SYSTEM CHECKS
Hydraulic system: verify pressure builds to setpoint within 60 seconds. Pneumatic system: verify supply pressure at gauge. Lubrication: verify auto-lube system has cycled. Coolant: verify coolant pump runs and flow is established.

STEP 4 — SAFETY SYSTEM VERIFICATION (mandatory)
Test each E-stop button: press, verify machine stops. Reset and verify machine restarts. Test light curtain (if equipped): break beam, verify machine stops. For presses: test two-hand control (both buttons required to cycle).

STEP 5 — WARM-UP
CNC machines: run spindle warm-up program. Hydraulic machines: cycle at low pressure/speed for 10 minutes. Conveyors: run unloaded for 2 minutes before loading.

SHUTDOWN PROCEDURE:

STEP 1 — COMPLETE CURRENT PRODUCTION CYCLE
Do not perform emergency stop for planned shutdown.

STEP 2 — STOP PRODUCTION
Move machine to home or safe position. Turn off coolant/lubricant supply. Stop all motion.

STEP 3 — CONTROLLED POWER-DOWN
HMI: initiate shutdown sequence or acknowledge shutdown → PLC shutdown → Hydraulic pump OFF → Control power OFF → Main disconnect OFF.

STEP 4 — POST-SHUTDOWN INSPECTION
Clean machine and surrounding area. Remove all tooling if no production tomorrow. Lock disconnect if machine is not to be used (use personal lock per LOTO SOP-001 if maintenance is planned).""",
    },
    {
        "sop_id": "SOP-009",
        "title": "Preventive Maintenance Checklist",
        "category": "Maintenance",
        "estimated_duration_min": 120,
        "safety_critical": False,
        "content": """STANDARD OPERATING PROCEDURE: PREVENTIVE MAINTENANCE CHECKLIST
SOP-009 | Revision 1

PURPOSE: Standardize preventive maintenance activities to maximize equipment reliability.

ESTIMATED TIME: 1-3 hours depending on equipment type

GENERAL PM PROCEDURE:

STEP 1 — WORK ORDER PREPARATION
Obtain PM work order from CMMS. Gather all required parts and materials listed on work order. Review equipment-specific maintenance manual chapter for this PM interval. Obtain any required permits (LOTO, confined space, hot work).

STEP 2 — LOTO IF REQUIRED
All internal inspections and component replacement requires LOTO per SOP-001.

STEP 3 — INSPECTION TASKS (complete ALL applicable items):
MECHANICAL: Check all fastener torques, inspect belts and chains for wear, measure shaft alignment, check coupling condition, inspect guards and covers for damage, verify all lubrication points are serviced.
ELECTRICAL: Check terminal connections for corrosion and torque, inspect cable insulation, test all safety devices, verify motor current within nameplate spec, check VFD fault history.
HYDRAULIC: Check fluid level and condition, replace filters per schedule, check hose condition, verify pressures at test points, look for external leaks.
PNEUMATIC: Check filter/regulator/lubricator, drain moisture traps, verify actuator speeds, check solenoid valve operation.
INSTRUMENTATION: Calibrate sensors per schedule, clean sensor faces, verify switch setpoints.

STEP 4 — LUBRICATION
Use only approved lubricants per lubrication chart. Document quantities used. Do not mix lubricant types. Clean excess grease from bearings to prevent contamination accumulation.

STEP 5 — FUNCTION TEST
After PM, run equipment through full operating cycle before returning to production. Verify all functions correct. Check all safety device operation.

STEP 6 — DOCUMENTATION
Complete ALL checklist items on work order (pass/fail/N/A). Document any deficiencies found. Create follow-up work orders for any items that could not be corrected. Sign and date work order. Update equipment history in CMMS.""",
    },
    {
        "sop_id": "SOP-010",
        "title": "Coolant System Flush",
        "category": "Maintenance",
        "estimated_duration_min": 150,
        "safety_critical": False,
        "content": """STANDARD OPERATING PROCEDURE: COOLANT SYSTEM FLUSH AND REFILL
SOP-010 | Revision 1

PURPOSE: Remove degraded coolant, biofilm, and contaminants from CNC machine coolant systems.

REQUIRED TOOLS:
• System cleaner chemical (P/N: COOL-CLEAN-5L)
• Fresh coolant concentrate (per machine specification)
• Refractometer
• pH test strips (range 7-11)
• Waste coolant containers (properly labeled)
• Absorbent pads
• PPE: safety glasses, nitrile gloves, chemical-resistant apron

ESTIMATED TIME: 2.5 hours

SAFETY: Coolant may contain biocides and cutting fluid additives. Wear PPE. Dispose of waste coolant as industrial waste per local regulations — do not pour down drain.

PROCEDURE:

STEP 1 — TEST CURRENT COOLANT
Measure concentration with refractometer (compare to spec). Measure pH with test strips (spec: 8.5-9.5). Smell for rancidity (sour/sulphur smell indicates bacterial growth). If rancid, add coolant biocide and continue flush.

STEP 2 — DRAIN CURRENT COOLANT
Remove coolant tank access panel. Pump out coolant with transfer pump into labeled waste containers. Wipe interior of tank with clean rags to remove sludge.

STEP 3 — SYSTEM CLEAN CYCLE
Fill tank with diluted system cleaner (1:20 ratio per label). Run coolant pump for 30 minutes with coolant flowing through all lines. Remove and inspect coolant filter — discard if loaded with debris. Drain cleaning solution into waste containers.

STEP 4 — FLUSH WITH WATER
Fill tank with clean water. Run pump for 10 minutes. Drain completely.

STEP 5 — REFILL WITH FRESH COOLANT
Mix coolant in a clean container: add concentrate to water (never add water to concentrate). Target: 8-10% concentration for aluminum, 10-12% for ferrous metals. Fill tank to MAX line through 100-micron strainer. Run pump to circulate.

STEP 6 — VERIFY CONCENTRATION AND pH
After 10 minutes of circulation, take sample with refractometer. Verify concentration (8-10° Brix). Check pH (target: 8.5-9.5). If pH low, add pH buffer (consult coolant supplier). Record results in equipment log.""",
    },
    {
        "sop_id": "SOP-011",
        "title": "Gearbox Oil Change",
        "category": "Mechanical",
        "estimated_duration_min": 90,
        "safety_critical": False,
        "content": """STANDARD OPERATING PROCEDURE: GEARBOX OIL CHANGE
SOP-011 | Revision 1

PURPOSE: Drain and replace gearbox lubricating oil at scheduled intervals to maintain gearbox health.

REQUIRED TOOLS:
• Drain plug wrench (size varies by gearbox)
• Oil drain pan (minimum 10L capacity)
• Fresh gear oil (grade per gearbox nameplate)
• Oil sample bottle
• Funnel
• PPE: safety glasses, nitrile gloves, apron

ESTIMATED TIME: 1-1.5 hours

PROCEDURE:

STEP 1 — PREPARE AND LOTO
Perform LOTO per SOP-001. Allow gearbox to cool to <60°C (warm oil drains better, but not hot). Place drain pan under gearbox drain plug.

STEP 2 — TAKE OIL SAMPLE BEFORE DRAIN
Remove sample port plug (typically 1/4 NPT). Use sample pump to extract 100mL sample. Label with: date, machine ID, oil type, hours since last change. Send to oil analysis lab — results guide future change intervals.

STEP 3 — DRAIN OIL
Remove drain plug — oil will flow quickly, direct into pan. Allow to drain for 15-20 minutes. Inspect drain plug for magnetic chip accumulation: some chips normal, excessive metallic debris indicates internal wear — consult engineer.

STEP 4 — INSPECT AND CLEAN
Look through drain port with flashlight — look for sludge, water (milky appearance), or metallic particles on magnetic drain plug. Clean drain plug with lint-free rag. Replace drain plug copper washer if worn.

STEP 5 — REINSTALL DRAIN PLUG
Reinstall drain plug with new copper washer. Torque to 35 N·m (or per gearbox spec). DO NOT overtorque aluminum gearboxes.

STEP 6 — FILL WITH FRESH OIL
Remove fill plug (usually top of gearbox). Using funnel, fill slowly with correct oil grade (check nameplate: typically ISO VG 220 or 320). Fill to correct level — check dipstick or sight glass. Replace fill plug.

STEP 7 — RUN AND CHECK
Remove LOTO. Start equipment for 5 minutes. Check for leaks at drain plug and fill plug. Recheck oil level after running (oil circulates and level may drop slightly). Document: date, oil type and quantity, sample sent to lab.""",
    },
    {
        "sop_id": "SOP-012",
        "title": "Vision System Calibration",
        "category": "Controls",
        "estimated_duration_min": 60,
        "safety_critical": False,
        "content": """STANDARD OPERATING PROCEDURE: VISION SYSTEM CALIBRATION
SOP-012 | Revision 1

PURPOSE: Calibrate machine vision inspection systems to maintain measurement accuracy and reduce false rejects.

REQUIRED TOOLS:
• Calibration target (P/N: CAL-TARGET-001, NIST-traceable)
• Vision system software (laptop or HMI)
• Cleaning kit: lint-free cloth, isopropyl alcohol
• Micrometer (for reference measurements)

ESTIMATED TIME: 45-60 minutes

PROCEDURE:

STEP 1 — ENVIRONMENT PREPARATION
Ensure ambient lighting is stable — disable any variable lights that could affect camera. Verify camera lens and protective window are clean (clean with IPA and lint-free cloth if needed). Allow camera to warm up for 10 minutes before calibration.

STEP 2 — ACCESS CALIBRATION MODE
Access vision controller: HMI → Vision System → Calibration Mode. Enter supervisor password. System will prompt to confirm calibration target is in position.

STEP 3 — PLACE CALIBRATION TARGET
Place calibration target (P/N: CAL-TARGET-001) in the field of view at the standard inspection position. Target must be flat and perpendicular to camera optical axis (use angle gauge — max 1° tilt).

STEP 4 — RUN CALIBRATION ROUTINE
Select: Calibration → Full Calibration. System will capture multiple images of the target pattern. Progress shown on screen. Do not disturb the target during calibration (approximately 2 minutes).

STEP 5 — VERIFY CALIBRATION RESULTS
System will display calibration results: Pixel/mm ratio, Distortion coefficients, Reprojection error (target: <0.5 pixels). If reprojection error >1.0 pixel: clean lens, recheck target position, repeat calibration.

STEP 6 — FUNCTIONAL VERIFICATION
Remove calibration target. Place known good reference part in inspection position. Run inspection: verify all dimensions read within ±0.1mm of reference measurements from micrometer. Run 5 known-good parts — all must pass. Run 3 known-reject parts — all must fail.

STEP 7 — DOCUMENT
Record in calibration log: date, system ID, reprojection error, reference part measurements, pass/fail results. Next calibration due: 6 months or if significant temperature change (>10°C) occurs in manufacturing area.""",
    },
    {
        "sop_id": "SOP-013",
        "title": "Electrical Panel Inspection",
        "category": "Electrical",
        "estimated_duration_min": 90,
        "safety_critical": True,
        "content": """STANDARD OPERATING PROCEDURE: ELECTRICAL PANEL INSPECTION
SOP-013 | Revision 2 | Safety-Critical — Qualified Electrician Only

PURPOSE: Perform periodic inspection of electrical control panels to identify loose connections, overheating, and equipment degradation.

REQUIRED QUALIFICATIONS: Must be a qualified electrician (NFPA 70E Arc Flash trained, PPE Category assessed).

REQUIRED TOOLS:
• Infrared thermometer or thermal camera (for energized inspection)
• Clamp meter (true RMS)
• Torque driver (set)
• PPE: Arc flash suit (proper PPE category for voltage/available fault current), face shield, insulating gloves rated for voltage present, safety shoes

ESTIMATED TIME: 1.5 hours per panel

PROCEDURE:

STEP 1 — IDENTIFY ARC FLASH HAZARD
Review arc flash label on panel door. Verify PPE category required. If no arc flash label: DO NOT open panel — call electrical engineer.

STEP 2 — ENERGIZED THERMAL INSPECTION (with proper PPE)
Open panel door with all PPE on. Use thermal camera to scan all components: breakers, terminals, busswork, contactors. Temperature >20°C above ambient on a connection indicates a problem — investigate. Temperature >40°C above ambient: shut down circuit immediately and repair.

STEP 3 — DOCUMENT THERMAL FINDINGS
Photograph any hot spots with thermal camera. Record temperatures and locations.

STEP 4 — DE-ENERGIZE FOR MECHANICAL INSPECTION
Perform LOTO per SOP-001. Verify 0V at panel bus before removing PPE.

STEP 5 — INSPECT CONNECTIONS
Check all terminal block connections with torque driver (typical spec: 0.5-0.8 N·m for 2.5mm² conductors). Retorque any loose connections. Inspect all connections for: corrosion (green/white deposits), overheating (discoloration of insulation or terminals), loose or broken wires.

STEP 6 — INSPECT COMPONENTS
Check breaker operation: manually exercise all breakers (trip and reset). Inspect contactors for worn contacts (pitting, carbon buildup). Check fuses: measure resistance — should be <1Ω. Inspect cooling: clean fan filters, verify fan operation.

STEP 7 — RESTORE POWER AND VERIFY
Restore per LOTO procedure. Verify all functions operational. Document all findings in inspection record.""",
    },
    {
        "sop_id": "SOP-014",
        "title": "Vibration Analysis Walkthrough",
        "category": "Predictive Maintenance",
        "estimated_duration_min": 60,
        "safety_critical": False,
        "content": """STANDARD OPERATING PROCEDURE: VIBRATION ANALYSIS WALKTHROUGH
SOP-014 | Revision 1

PURPOSE: Perform periodic vibration measurements to detect developing bearing or mechanical faults before failure.

REQUIRED TOOLS:
• Vibration meter with accelerometer (P/N: VIB-METER-001)
• Calibrated accelerometer (ISO 10816 compatible)
• Measurement data sheet
• PPE: safety glasses, hearing protection

ESTIMATED TIME: 30-60 minutes per route

PROCEDURE:

STEP 1 — INSTRUMENT PREPARATION
Turn on vibration meter, verify battery life >50%. Check calibration date — recalibrate if >12 months. Allow meter to warm up 5 minutes.

STEP 2 — MEASUREMENT POINTS
For each motor: DE (drive end) bearing — horizontal, vertical, axial. NDE (non-drive end) bearing — horizontal, vertical. For pumps/gearboxes: each bearing location. Use the same measurement point each time (mark with paint pen).

STEP 3 — MEASUREMENT PROCEDURE
Hold accelerometer firmly against measurement point (do not lean — use adapter or magnetic base). Collect 30-second average reading. Record: overall vibration velocity (mm/s RMS), peak frequency if meter has FFT capability. Equipment must be running at normal operating speed.

STEP 4 — SEVERITY ASSESSMENT (ISO 10816-3 for industrial machines):
Green (Good): <2.3 mm/s RMS — normal
Yellow (Acceptable): 2.3-4.5 mm/s — monitor monthly
Orange (Alert): 4.5-7.1 mm/s — inspect, increase monitoring frequency
Red (Danger): >7.1 mm/s — take out of service, investigate immediately

STEP 5 — FREQUENCY ANALYSIS (if FFT equipped)
Look for: 1× running speed (imbalance), 2× running speed (misalignment), Ball pass frequency (bearing fault), Gear mesh frequency (gear fault). Compare to baseline spectrum established at commissioning.

STEP 6 — DOCUMENT AND TREND
Enter all readings in vibration database by equipment ID and point. Compare to previous readings — trend increase is as important as absolute value. If reading has increased >50% since last measurement, escalate for investigation. Generate monthly vibration trend report.""",
    },
    {
        "sop_id": "SOP-015",
        "title": "Work Order Documentation Standard",
        "category": "Administration",
        "estimated_duration_min": 15,
        "safety_critical": False,
        "content": """STANDARD OPERATING PROCEDURE: WORK ORDER DOCUMENTATION STANDARD
SOP-015 | Revision 2

PURPOSE: Ensure complete and accurate maintenance records for equipment history, compliance, and reliability analysis.

ESTIMATED TIME: 10-15 minutes per work order

WHY THIS MATTERS: Complete work orders enable: identifying repeat failures (bad actors), predicting remaining equipment life, justifying capital replacement, compliance audits, and training new technicians.

WORK ORDER FIELDS — ALL ARE REQUIRED:

IDENTIFICATION:
• Work Order Number (auto-assigned by CMMS)
• Equipment Asset Tag (e.g., CNC-001, PUMP-003)
• Equipment Name and Location
• Work Order Type: Corrective / Preventive / Predictive / Emergency

TIMING:
• Date/Time failure reported
• Date/Time work started
• Date/Time work completed
• Total labor hours (not elapsed time — actual hours worked)

FAULT DESCRIPTION (by initial responder):
Describe exactly what was observed: sounds, visual indicators, alarm codes, process behavior. Be specific. "Machine not working" is unacceptable. "Spindle stopped with alarm E-0423 at 1400 RPM, loud grinding noise preceded shutdown" is correct.

ROOT CAUSE (required for corrective maintenance):
Identify the underlying reason for the failure, not just the failed component. "Motor failed" is not a root cause. "Motor bearing failed due to contaminated grease — grease nipple cover missing allowing coolant ingress" is correct.

CORRECTIVE ACTIONS TAKEN:
List every action taken: numbered steps, parts replaced with part numbers, measurements taken. Enough detail that another technician could verify your work.

PARTS USED:
Every part used must be recorded: part number, description, quantity, storeroom location. This drives inventory management.

TECHNICIAN SIGN-OFF:
Technician name and certification level. Supervisor review signature for LOTO work.

QUALITY CHECK:
Before closing work order: Did you address the root cause (not just the symptom)? Did you test the equipment under production conditions? Did you clean up all tools and materials? Did you reset all safety devices?""",
    },
]

TECHNICIAN_NAMES = {
    "L1": ["Mike Torres", "Sarah Chen", "Derek Walsh", "Priya Patel", "James Okafor", "Amy Liu"],
    "L2": ["Carlos Rodriguez", "Ellen Park", "Tom Briggs", "Natasha Kumar", "Kevin Nguyen"],
    "L3": ["Robert Harrison", "Diana Strauss", "Marco Esposito"],
}

FAULT_TEMPLATES = {
    "CNC": [
        ("Spindle alarm {code} triggered during milling operation on part #P{num}. Machine stopped mid-cut.", "Worn spindle bearings causing vibration beyond alarm threshold. Bearings showed heat discoloration."),
        ("Machine stopped with axis servo fault on {axis} axis. Tool path was incomplete.", "Servo drive overheated due to blocked cooling vent. Drive internal temperature exceeded 75°C limit."),
        ("Coolant flow sensor alarm during high-speed turning operation.", "Clogged coolant filter restricting flow. Filter was 3 months overdue for replacement."),
        ("ATC magazine jammed when trying to retrieve tool T{num}.", "Chip accumulation in tool pot prevented tool holder from seating properly."),
        ("Z-axis drift observed on parts — dimensions off by 0.15mm after lunch break.", "Thermal expansion of ballscrew not fully compensated in G54 work offset. Compensation parameters needed update."),
    ],
    "CONV": [
        ("Belt tracking off to the right side, edge wear visible on belt.", "Right-side take-up bolt loose — vibration had backed off 3 turns over 2 months."),
        ("Drive motor tripped on thermal overload. Belt stopped suddenly.", "Product jam under side guide rail causing motor to overload. Guide rail had shifted."),
        ("Photo eye sensor on zone 3 giving false triggers, causing unnecessary stops.", "Dust and coolant mist coating sensor lens. Cleaning resolved issue."),
        ("Belt splice separated at approximately 2/3 through splice length.", "Mechanical splice pins corroded. Splice was 4 years old, past recommended replacement interval."),
        ("VFD fault F007 on conveyor drive — motor insulation warning.", "Motor winding ground fault developing due to coolant intrusion through cable entry."),
    ],
    "PRESS": [
        ("Press not achieving rated tonnage — forming parts out of spec.", "Hydraulic filter severely clogged restricting pump output. Last filter change was 14 months ago."),
        ("Die protection fault on every cycle — no product in die.", "Die sensor bracket shifted from die impact, sensor no longer aligned with product."),
        ("Hydraulic oil temperature alarm — system shutting down on high temp.", "Oil cooler fins blocked with 2 years of dust accumulation. Cooler throughput reduced by 60%."),
        ("Slide position encoder giving intermittent fault — press stopping randomly.", "Encoder cable chafing against sheet metal edge inside frame. Cable intermittently shorting."),
        ("Hydraulic pump making grinding noise and pressure unstable.", "Pump shaft seal failed allowing air ingestion causing cavitation damage to pump vanes."),
    ],
    "PUMP": [
        ("Loud rattling noise from pump, flow reduced by approximately 30%.", "Cavitation due to suction strainer clogged with sludge. Pump was starving for fluid."),
        ("Mechanical seal dripping steadily — approximately 1 drop per second.", "Seal faces scored by metallic contamination in fluid. Seal replaced along with fluid filtration upgrade."),
        ("Motor pulling high amps — VFD showing 115% of rated current.", "Pump impeller wear ring clearance exceeded 0.8mm, causing excessive recirculation."),
        ("Vibration level increased significantly on pump bearing measurement.", "Pump-motor misalignment developed due to loose motor mounting bolts — 4 bolts found loose."),
        ("Flow rate below minimum setpoint despite pump running.", "Air leak at suction flange gasket — gasket had deteriorated and was bypassing fluid."),
    ],
    "PLC": [
        ("I/O fault on remote rack — production line stopped.", "EtherNet/IP switch port failed. Switch was 8 years old. Replaced with managed switch."),
        ("PLC battery alarm — clock was incorrect after power outage.", "Battery dead after 4 years. Clock reset to 1/1/2000 after power loss."),
        ("Safety relay fault preventing restart after E-stop.", "E-stop button on pendant had sticking contact — button mechanically worn."),
        ("Intermittent I/O on analog input card — process readings erratic.", "Terminal block corrosion on analog input card due to humidity in panel. Terminal replaced."),
        ("HMI lost communication with PLC after panel cleaning.", "Ethernet cable unseated during panel cleaning. Cable reseated and secured with cable tie."),
    ],
}

PARTS_BY_TYPE = {
    "CNC": ["Spindle bearing set", "Coolant filter cartridge", "Way wiper set", "Servo encoder cable", "ATC magazine chain", "Belt drive belt", "Coolant pump impeller"],
    "CONV": ["Belt splice kit", "Drive chain section", "Photo eye sensor", "Take-up bolt set", "Drive pulley lagging", "Motor contactor", "Conveyor belt section"],
    "PRESS": ["Hydraulic filter element", "Cylinder seal kit", "Pressure relief valve", "Die sensor bracket", "Hydraulic pump seal kit", "Pressure gauge", "Counterbalance valve"],
    "PUMP": ["Mechanical seal kit", "Bearing set", "Suction strainer", "Coupling spider", "Wear ring set", "Motor capacitor", "Pressure gauge"],
    "PLC": ["PLC battery", "Ethernet switch", "Terminal block set", "I/O module", "Fuse set", "E-stop button", "Safety relay"],
}


def create_tables():
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables created/verified.")


def seed_users(db: Session):
    from models.orm_models import User
    users = [
        {"email": "tech_l1@axiom.com", "password": "axiom2024", "role": "technician_l1"},
        {"email": "tech_l2@axiom.com", "password": "axiom2024", "role": "technician_l2"},
        {"email": "engineer@axiom.com", "password": "axiom2024", "role": "engineer"},
    ]
    for u in users:
        existing = db.query(User).filter(User.email == u["email"]).first()
        if not existing:
            user = User(
                email=u["email"],
                hashed_password=pwd_context.hash(u["password"]),
                role=u["role"],
            )
            db.add(user)
    db.commit()
    logger.info("Users seeded.")


def seed_equipment(db: Session):
    from models.orm_models import Equipment
    base_date = datetime(2018, 1, 1)
    criticality_map = {e["asset_tag"]: CRITICALITY_BY_TYPE[e["type"]][i % 4]
                       for i, e in enumerate(EQUIPMENT_DATA)}
    for i, eq in enumerate(EQUIPMENT_DATA):
        existing = db.query(Equipment).filter(Equipment.asset_tag == eq["asset_tag"]).first()
        if existing:
            continue
        install_date = base_date + timedelta(days=random.randint(0, 1000))
        last_pm = datetime.now() - timedelta(days=random.randint(10, 120))
        equipment = Equipment(
            asset_tag=eq["asset_tag"],
            name=eq["name"],
            manufacturer=eq["manufacturer"],
            model_number=eq["model_number"],
            location=eq["location"],
            install_date=install_date.strftime("%Y-%m-%d"),
            last_pm_date=last_pm.strftime("%Y-%m-%d"),
            criticality=criticality_map[eq["asset_tag"]],
            status=random.choices(
                ["operational", "operational", "operational", "degraded", "under_maintenance"],
                weights=[60, 60, 60, 15, 5]
            )[0],
        )
        db.add(equipment)
    db.commit()
    logger.info(f"Equipment seeded: {len(EQUIPMENT_DATA)} items.")


def seed_alarm_codes(db: Session):
    from models.orm_models import AlarmCode
    count = 0
    for eq in EQUIPMENT_DATA:
        eq_type = eq["type"]
        templates = ALARM_TEMPLATES.get(eq_type, [])
        num_alarms = random.randint(6, 9)
        for j in range(num_alarms):
            tmpl = templates[j % len(templates)]
            n = random.randint(100, 9999)
            axis = random.choice(["X", "Y", "Z", "A"])
            zone = random.randint(1, 5)
            code_str = tmpl["code"].format(n=n, axis=axis, zone=zone)
            alarm_code_val = f"{eq['asset_tag']}-{code_str}"
            existing = db.query(AlarmCode).filter(AlarmCode.alarm_code == alarm_code_val).first()
            if existing:
                continue
            related = [f"{eq['asset_tag']}-E-{random.randint(100, 9999):04d}" for _ in range(random.randint(1, 3))]
            alarm = AlarmCode(
                asset_tag=eq["asset_tag"],
                alarm_code=alarm_code_val,
                severity=tmpl["severity"],
                short_description=tmpl["desc"].format(axis=axis, zone=zone, n=n, num=n),
                likely_causes=json.dumps(tmpl["causes"]),
                immediate_actions=json.dumps(tmpl["actions"]),
                requires_expert=tmpl["severity"] == "critical" and random.random() > 0.4,
                related_alarm_codes=json.dumps(related),
            )
            db.add(alarm)
            count += 1
    db.commit()
    logger.info(f"Alarm codes seeded: {count} items.")


def seed_maintenance_logs(db: Session):
    from models.orm_models import MaintenanceLog
    existing_count = db.query(MaintenanceLog).count()
    if existing_count >= 800:
        logger.info(f"Maintenance logs already seeded: {existing_count} items.")
        return

    count = 0
    start_date = datetime.now() - timedelta(days=3 * 365)

    for eq in EQUIPMENT_DATA:
        eq_type = eq["type"]
        fault_list = FAULT_TEMPLATES.get(eq_type, [])
        num_logs = random.randint(35, 45)

        for _ in range(num_logs):
            fault_tmpl = random.choice(fault_list)
            fault_desc, root_cause = fault_tmpl
            n = random.randint(1000, 9999)
            axis = random.choice(["X", "Y", "Z"])
            num_small = random.randint(1, 99)
            fault_desc = fault_desc.format(code=f"E-{n}", axis=axis, num=num_small)

            tech_level = random.choices(["L1", "L2", "L3"], weights=[50, 35, 15])[0]
            tech_name = random.choice(TECHNICIAN_NAMES[tech_level])
            log_date = start_date + timedelta(days=random.randint(0, 3 * 365))

            alarms_db = db.query(AlarmCode).filter(AlarmCode.asset_tag == eq["asset_tag"]).all()
            triggered = random.sample([a.alarm_code for a in alarms_db], k=min(random.randint(1, 3), len(alarms_db))) if alarms_db else []

            was_resolved = random.random() < 0.95
            required_escalation = random.random() < 0.20

            parts_pool = PARTS_BY_TYPE.get(eq_type, [])
            parts = random.sample(parts_pool, k=random.randint(0, min(3, len(parts_pool)))) if was_resolved and random.random() > 0.4 else []

            resolution_steps = "\n".join([
                f"{i+1}. {step}" for i, step in enumerate([
                    f"Performed LOTO on {eq['asset_tag']} per SOP-001.",
                    f"Inspected and diagnosed fault condition.",
                    f"{'Replaced ' + random.choice(parts) if parts else 'Cleaned and adjusted affected component'}.",
                    f"Tested equipment under normal operating conditions.",
                    f"Documented findings and updated equipment log.",
                ])
            ])

            log = MaintenanceLog(
                asset_tag=eq["asset_tag"],
                log_date=log_date.strftime("%Y-%m-%d"),
                technician_name=tech_name,
                technician_level=tech_level,
                fault_description=fault_desc,
                alarm_codes_triggered=json.dumps(triggered),
                root_cause_identified=root_cause,
                resolution_steps=resolution_steps,
                parts_replaced=json.dumps(parts),
                resolution_time_hours=round(random.uniform(0.5, 8.0), 1),
                was_resolved=was_resolved,
                required_escalation=required_escalation,
                resolution_rating=random.randint(3, 5) if was_resolved else None,
            )
            db.add(log)
            count += 1

    db.commit()
    logger.info(f"Maintenance logs seeded: {count} items.")


def embed_to_chromadb():
    """Embed manuals, SOPs, and resolution chunks into ChromaDB."""
    import chromadb
    from sentence_transformers import SentenceTransformer

    chroma_dir = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
    os.makedirs(chroma_dir, exist_ok=True)

    logger.info("Loading sentence transformer model...")
    model = SentenceTransformer("all-MiniLM-L6-v2")

    client = chromadb.PersistentClient(path=chroma_dir)

    # ── MANUALS ──────────────────────────────────────────────────────────────
    manuals_col = client.get_or_create_collection("manuals")
    existing_manuals = manuals_col.count()

    if existing_manuals < 20:
        logger.info("Embedding manual documents...")
        manual_docs, manual_ids, manual_metas = [], [], []
        for eq_type, chapters in MANUAL_CONTENT.items():
            for chapter_name, content in chapters.items():
                doc_id = f"MANUAL-{eq_type}-{chapter_name.upper()[:4]}"
                manual_docs.append(content)
                manual_ids.append(doc_id)
                manual_metas.append({
                    "asset_type": eq_type,
                    "chapter": chapter_name,
                    "doc_id": doc_id,
                    "page_estimate": len(content) // 250,
                    "title": f"{eq_type} Manual — {chapter_name}",
                })
        embeddings = model.encode(manual_docs, show_progress_bar=True).tolist()
        manuals_col.upsert(documents=manual_docs, embeddings=embeddings, ids=manual_ids, metadatas=manual_metas)
        logger.info(f"Manuals embedded: {len(manual_docs)} documents.")
    else:
        logger.info(f"Manuals already embedded: {existing_manuals} documents.")

    # ── SOPs ─────────────────────────────────────────────────────────────────
    sops_col = client.get_or_create_collection("sops")
    existing_sops = sops_col.count()

    if existing_sops < 15:
        logger.info("Embedding SOP documents...")
        sop_docs, sop_ids, sop_metas = [], [], []
        for sop in SOP_CONTENT:
            sop_docs.append(sop["content"])
            sop_ids.append(sop["sop_id"])
            sop_metas.append({
                "sop_id": sop["sop_id"],
                "title": sop["title"],
                "category": sop["category"],
                "estimated_duration_min": sop["estimated_duration_min"],
                "safety_critical": str(sop["safety_critical"]),
            })
        embeddings = model.encode(sop_docs, show_progress_bar=True).tolist()
        sops_col.upsert(documents=sop_docs, embeddings=embeddings, ids=sop_ids, metadatas=sop_metas)
        logger.info(f"SOPs embedded: {len(sop_docs)} documents.")
    else:
        logger.info(f"SOPs already embedded: {existing_sops} documents.")

    # ── RESOLUTIONS ──────────────────────────────────────────────────────────
    resolutions_col = client.get_or_create_collection("resolutions")
    existing_resolutions = resolutions_col.count()

    if existing_resolutions < 200:
        logger.info("Embedding resolution knowledge chunks...")
        db = SessionLocal()
        try:
            from models.orm_models import MaintenanceLog
            logs = db.query(MaintenanceLog).filter(
                MaintenanceLog.was_resolved == True,
                MaintenanceLog.resolution_rating >= 3,
            ).order_by(MaintenanceLog.resolution_rating.desc()).limit(200).all()

            res_docs, res_ids, res_metas = [], [], []
            for log in logs:
                parts = json.loads(log.parts_replaced) if log.parts_replaced else []
                alarms = json.loads(log.alarm_codes_triggered) if log.alarm_codes_triggered else []
                parts_str = ", ".join(parts) if parts else "none"
                alarms_str = ", ".join(alarms) if alarms else "none"
                content = (
                    f"Asset: {log.asset_tag} | "
                    f"Fault: {log.fault_description} | "
                    f"Alarm: {alarms_str} | "
                    f"Cause: {log.root_cause_identified} | "
                    f"Resolution: {log.resolution_steps} | "
                    f"Parts: {parts_str} | "
                    f"Outcome: resolved in {log.resolution_time_hours} hours | "
                    f"Quality: {log.resolution_rating}/5 | "
                    f"Technician Level: {log.technician_level}"
                )
                res_docs.append(content)
                res_ids.append(f"RES-{log.id}")
                res_metas.append({
                    "asset_tag": log.asset_tag,
                    "log_id": str(log.id),
                    "resolution_rating": str(log.resolution_rating or 3),
                    "technician_level": log.technician_level,
                    "log_date": str(log.log_date),
                    "title": f"Resolution Log #{log.id} — {log.asset_tag}",
                })

            embeddings = model.encode(res_docs, show_progress_bar=True).tolist()
            resolutions_col.upsert(documents=res_docs, embeddings=embeddings, ids=res_ids, metadatas=res_metas)
            logger.info(f"Resolutions embedded: {len(res_docs)} documents.")
        finally:
            db.close()
    else:
        logger.info(f"Resolutions already embedded: {existing_resolutions} documents.")


def seed_prompt_performance(db: Session):
    """Seed initial prompt performance records."""
    from models.orm_models import PromptPerformance
    prompts = [
        ("fault_diagnosis", "1.0.0", True),
        ("report_generator", "1.0.0", True),
        ("eval_judge", "1.0.0", True),
        ("intent_classifier", "1.0.0", True),
    ]
    for name, version, is_active in prompts:
        existing = db.query(PromptPerformance).filter(
            PromptPerformance.prompt_name == name,
            PromptPerformance.version == version,
        ).first()
        if not existing:
            perf = PromptPerformance(
                prompt_name=name,
                version=version,
                avg_faithfulness=0.0,
                avg_rating=None,
                avg_latency_ms=0.0,
                sample_count=0,
                is_active=is_active,
            )
            db.add(perf)
    db.commit()
    logger.info("Prompt performance records seeded.")


def print_summary(db: Session):
    from models.orm_models import Equipment, AlarmCode, MaintenanceLog, User
    import chromadb

    chroma_dir = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
    chroma_client = chromadb.PersistentClient(path=chroma_dir)

    print("\n" + "="*60)
    print("AXIOM SEED DATA SUMMARY")
    print("="*60)
    print(f"Equipment records:     {db.query(Equipment).count()}")
    print(f"Alarm codes:           {db.query(AlarmCode).count()}")
    print(f"Maintenance logs:      {db.query(MaintenanceLog).count()}")
    print(f"Users:                 {db.query(User).count()}")
    print()
    print("ChromaDB Collections:")
    for coll_name in ["manuals", "sops", "resolutions"]:
        try:
            coll = chroma_client.get_collection(coll_name)
            print(f"  {coll_name:20s}: {coll.count()} documents")
        except Exception:
            print(f"  {coll_name:20s}: NOT FOUND")
    print("="*60)


if __name__ == "__main__":
    logger.info("Starting AXIOM seed data generation...")
    create_tables()

    db = SessionLocal()
    try:
        seed_users(db)
        seed_equipment(db)
        seed_alarm_codes(db)
        seed_maintenance_logs(db)
        seed_prompt_performance(db)
        print_summary(db)
    finally:
        db.close()

    embed_to_chromadb()

    # Final summary with ChromaDB
    db = SessionLocal()
    try:
        print_summary(db)
    finally:
        db.close()

    logger.info("Seed data generation complete!")
