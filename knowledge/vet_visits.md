# Veterinary visits: data dictionary

Synthetic dataset for the error-injection experiments. This is the data dictionary a clinic would hand
an analyst: field meanings and intended formats, nothing about which values are wrong.

| Field (CSV) | JSON path | Meaning | Intended format |
|---|---|---|---|
| visit_id | visit_id | Visit identifier | V followed by 4 digits |
| clinic | clinic | Clinic where the visit took place | one of: Norfolk Animal Hospital, Chesapeake Pet Care, Virginia Beach Vet Clinic |
| species | pet.species | Animal species | Dog, Cat, Rabbit, Bird |
| breed | pet.breed | Breed (or "Mixed breed") | text |
| pet_name | pet.name | The pet's name | one name |
| age_years | pet.age_years | Age in whole years | integer |
| weight_kg | pet.weight_kg | Weight in kilograms | number |
| visit_date | dates.visit | Date of the visit (2024) | YYYY-MM-DD |
| discharge_date | dates.discharge | Date the pet went home; same day or later than the visit | YYYY-MM-DD |
| owner_phone | owner.phone | Owner's US phone number | (NNN) NNN-NNNN |
| state | owner.state | Owner's state | two-letter code: VA, NC, MD |
| fee_usd | billing.fee_usd | Visit fee in US dollars | number with 2 decimals |
