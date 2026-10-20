# openFDA drug adverse event reports: source documentation

Source: openFDA drug/event field reference (open.fda.gov/fields/drugevent.yaml, downloaded 2026-10-19,
copy in data/raw/docs/). Only the publisher's field definitions are included; no cleaning decisions.

- Each record is one adverse event report submitted to the FDA. All values are delivered as strings.
- openFDA states that its data are not validated.

| Field | Definition (openFDA) | Codes |
|---|---|---|
| `patient.patientonsetage` | Age of the patient when the event first occurred. | number, in the unit given by `patientonsetageunit` |
| `patient.patientonsetageunit` | The unit for the interval in `patientonsetage`. | 800 Decade, 801 Year, 802 Month, 803 Week, 804 Day, 805 Hour |
| `patient.patientsex` | The sex of the patient. | 0 Unknown, 1 Male, 2 Female |
| `patient.patientweight` | The patient weight, in kg (kilograms). | |
| `patient.drug[].medicinalproduct` | Drug name. May be the trade name (e.g. ADVIL) or the generic name (e.g. IBUPROFEN). Not systematically normalized; may contain misspellings or idiosyncratic descriptions. | |
| `patient.drug[].activesubstance.activesubstancename` | Product active ingredient, which may differ from other drug identifiers. | |
| `patient.drug[].drugdosagetext` | Additional detail about the dosage taken. Frequently unknown; occasionally a brief text description of the schedule. | |
| `patient.drug[].drugindication` | Indication for the drug's use. | |
| `patient.drug[].drugstartdate` | Date the patient began taking the drug. | format 102 = YYYYMMDD |
| `patient.reaction[].reactionmeddrapt` | Patient reaction, as a MedDRA term (standardized medical terminology), encoded in British English (e.g. "Diarrhoea"). | |

Related codes not in the study fields: `drugcharacterization` 1 Suspect, 2 Concomitant, 3 Interacting;
`patientagegroup` 1 Neonate, 2 Infant, 3 Child, 4 Adolescent, 5 Adult, 6 Elderly.
