"""Generate 3 synthetic equipment service manuals as PDFs (fictional devices, no real manuals).

Usage: python day08_ingestion/make_manuals.py   -> writes data/manuals/*.pdf
Replace these with the official bootcamp manuals when available.
"""

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT = Path(__file__).parent / "data" / "manuals"
styles = getSampleStyleSheet()

MANUALS = {
    "aerovent_v300_ventilator.pdf": ("AeroVent V300 ICU Ventilator — Service Manual", [
        ("1. Safety", [
            "The AeroVent V300 is life-support equipment. Never service the ventilator while it is connected to a patient. "
            "Before any maintenance, move the patient to a backup ventilator or manual bag ventilation and disconnect mains power.",
            "Only trained biomedical engineers may open the rear housing. The internal power supply holds a charge for up to "
            "5 minutes after disconnection.",
        ]),
        ("2. Alarm reference", [
            "The V300 groups alarms by priority. High-priority alarms sound a continuous tone and flash red; medium-priority "
            "alarms flash yellow and repeat every 15 seconds.",
            ("table", [["Alarm", "Priority", "Likely cause", "First action"],
                       ["Low pressure", "High", "Circuit leak or disconnection", "Check circuit and exhalation valve"],
                       ["High pressure", "High", "Kinked tube, secretions, coughing", "Check airway, suction patient"],
                       ["O2 supply fail", "High", "Wall O2 pressure below 2.8 bar", "Switch to cylinder supply"],
                       ["Check calibration", "Medium", "O2 sensor drift over 3%", "Run O2 sensor calibration"],
                       ["Battery low", "Medium", "Internal battery below 20%", "Connect mains power"]]),
            "If a high-priority alarm cannot be cleared within 60 seconds, ventilate the patient manually and log a critical ticket.",
        ]),
        ("3. Oxygen sensor calibration", [
            "The galvanic O2 sensor must be calibrated every 30 days and after every sensor replacement. Calibration takes about "
            "two minutes and uses room air (21%) and 100% oxygen as reference points.",
            "To calibrate: open Menu > Service > O2 Calibration, disconnect the patient, and follow the on-screen prompts. "
            "If calibration fails twice, the sensor has reached end of life. The expected sensor life is 12 months.",
        ]),
        ("4. Preventive maintenance", [
            "Preventive maintenance is required every 5,000 operating hours or every 6 months, whichever comes first. The PM kit "
            "(part number AV-PMK-300) contains the inlet air filter, the fan filter, the exhalation valve diaphragm and O-rings.",
            "During PM, run the full Extended Self Test (EST). The EST checks flow sensors, pressure transducers, valves and "
            "alarms, and takes about 12 minutes. Record the EST result in the service report.",
        ]),
        ("5. Battery", [
            "The internal lithium-ion battery runs the ventilator for 90 minutes at default settings when new. Replace the battery "
            "(part number AV-BAT-31) when runtime falls below 45 minutes or every 3 years.",
            "Store spare batteries at 40 to 60 percent charge in a cool, dry place. Do not let a battery fully discharge in storage.",
        ]),
    ]),
    "flowsure_p20_infusion_pump.pdf": ("FlowSure P20 Volumetric Infusion Pump — Service Manual", [
        ("1. Overview", [
            "The FlowSure P20 delivers fluids at 0.1 to 1200 mL/h with a rated accuracy of plus or minus 5 percent when used "
            "with FlowSure administration sets.",
            "The pump records the last 2,000 events, including alarms, rate changes and door openings, in its event log.",
        ]),
        ("2. Occlusion alarms", [
            "The downstream occlusion alarm triggers when line pressure exceeds the selected threshold: low 300 mmHg, "
            "medium 500 mmHg or high 900 mmHg. The upstream occlusion alarm triggers when the bag side of the set is blocked "
            "or the roller clamp is closed.",
            "False occlusion alarms with a clear line usually mean the pressure sensor needs cleaning or calibration. Clean the "
            "sensor window with a lint-free swab and 70 percent alcohol, then run Pressure Sensor Calibration from the service menu.",
        ]),
        ("3. Flow accuracy test", [
            "Test flow accuracy every 12 months and after any pump mechanism repair. Run the pump at 100 mL/h for 60 minutes "
            "into a graduated cylinder or onto a calibrated balance.",
            ("table", [["Set rate", "Duration", "Acceptable volume", "Action if outside"],
                       ["100 mL/h", "60 min", "95 to 105 mL", "Recalibrate pumping mechanism"],
                       ["10 mL/h", "60 min", "9.5 to 10.5 mL", "Check set loading, then recalibrate"],
                       ["1 mL/h", "120 min", "1.9 to 2.1 mL", "Replace pumping finger assembly"]]),
        ]),
        ("4. Door and latch", [
            "The door latch assembly (part number FS-DL-20) is a wear part. A pump with a broken latch must not be used because "
            "the set can unload and cause free flow.",
            "Replacing the latch takes about 20 minutes and requires a T10 Torx driver. After replacement, run the door sensor test.",
        ]),
        ("5. Battery and storage", [
            "The NiMH battery gives 6 hours of operation at 25 mL/h. Replace it (part number FS-BAT-6) every 2 years.",
            "Pumps in storage must be charged for 8 hours every 3 months to keep the battery healthy.",
        ]),
    ]),
    "vitalview_m8_patient_monitor.pdf": ("VitalView M8 Patient Monitor — Service Manual", [
        ("1. Parameters", [
            "The VitalView M8 measures ECG (3 or 5 lead), SpO2, non-invasive blood pressure (NIBP), respiration and two "
            "temperature channels. An optional module adds invasive pressure and EtCO2.",
        ]),
        ("2. SpO2 troubleshooting", [
            "If SpO2 shows dashes or drops to zero intermittently, first check probe placement, patient movement, cold "
            "extremities and nail polish. Then swap in a known good probe.",
            "If the fault stays with the monitor and not the probe, run the SpO2 module self-test from Service > Modules. "
            "A failed self-test means the SpO2 board (part number VV-SPO2-8) must be replaced.",
        ]),
        ("3. NIBP", [
            "If the NIBP cuff does not inflate, check the hose and cuff for leaks and run the NIBP leak test. The system must hold "
            "pressure with a loss of less than 6 mmHg per minute.",
            "NIBP accuracy must be verified against a reference manometer every 12 months, at 0, 50, 150 and 250 mmHg. "
            "The allowed error is plus or minus 3 mmHg.",
            ("table", [["Test point", "Allowed reading", "If outside"],
                       ["0 mmHg", "-3 to +3", "Zero the transducer"],
                       ["150 mmHg", "147 to 153", "Run NIBP calibration"],
                       ["250 mmHg", "247 to 253", "Replace NIBP pump module"]]),
        ]),
        ("4. Display", [
            "Screen flicker after warm-up is usually a failing backlight inverter (part number VV-INV-8). Touchscreen problems "
            "can often be fixed by running Touch Calibration from the service menu before replacing hardware.",
        ]),
        ("5. Preventive maintenance and cleaning", [
            "Preventive maintenance is due every 12 months and includes an electrical safety test, NIBP accuracy check, "
            "SpO2 simulator check, ECG simulator check and alarm volume test.",
            "Clean the housing with 70 percent isopropyl alcohol. Do not autoclave or immerse the monitor or its cables.",
        ]),
    ]),
}


def build(path: Path, title: str, sections) -> None:
    doc = SimpleDocTemplate(str(path), pagesize=A4, title=title)
    story = [Paragraph(title, styles["Title"]), Spacer(1, 12)]
    for i, (heading, blocks) in enumerate(sections):
        if i and i % 2 == 0:
            story.append(PageBreak())  # spread sections over several pages
        story.append(Paragraph(heading, styles["Heading2"]))
        for b in blocks:
            if isinstance(b, tuple) and b[0] == "table":
                t = Table(b[1], repeatRows=1)
                t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                                       ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                                       ("FONTSIZE", (0, 0), (-1, -1), 8)]))
                story += [t, Spacer(1, 8)]
            else:
                story += [Paragraph(b, styles["BodyText"]), Spacer(1, 6)]
    doc.build(story)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for fname, (title, sections) in MANUALS.items():
        build(OUT / fname, title, sections)
        print("wrote", OUT / fname)
