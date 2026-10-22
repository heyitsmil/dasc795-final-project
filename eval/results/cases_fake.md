# Example cases: fake

## beers

| Field | Before | What the FM found | Recommended action | FM result | Correct | Match |
|---|---|---|---|---|---|---|
| ounces | `12.0 OZ.` | whitespace_or_case: same value with different capitalisation (19 values; ounces in ['12.0 OZ.', '16.0 OZ.']) | map_values '12.0 OZ.' → '12.0 oz.' | `12.0 oz.` | `12` | no |
| abv | `0.045%` | **missed** | – | `–` | `0.045` | – |
| ibu | `N/A` | disguised_missing: placeholder value standing in for missing (124 values; ibu in ['N/A']) | set_null | `None` | `` | – |
| city | `Hayward WI` | **missed** | – | `–` | `Hayward` | – |

## hospital

| Field | Before | What the FM found | Recommended action | FM result | Correct | Match |
|---|---|---|---|---|---|---|
| type | `acute care hosxitals` | typo_variant: rare value one edit away from a frequent value (4 values; type in ['acute care hospitaxs', 'acute care hosxitals', 'acute caxe hospitals']) | map_values 'acute care hosxitals' → 'acute care hospitals' | `acute care hospitals` | `acute care hospitals` | yes |
| emergency_service | `yex` | typo_variant: rare value one edit away from a frequent value (2 values; emergency_service in ['yex']) | map_values 'yex' → 'yes' | `yes` | `yes` | yes |
| owner | `voxuntary non-profit - church` | typo_variant: rare value one edit away from a frequent value (5 values; owner in ['governxent - federal', 'proxrietary', 'prxprietary', 'voxuntary non-profit - church']) | map_values 'voxuntary non-profit - church' → 'voluntary non-profit - church' | `voluntary non-profit - church` | `voluntary non-profit - church` | yes |
| score | `x00%` | **missed** | – | `–` | `100%` | – |

## openfda_grouping: DENOSUMAB

| Raw name | Count | FM category |
|---|---|---|
| DENOSUMAB | 3 | Unknown |
| PROLIA | 1 | Unknown |

All in one category: False

## openfda_grouping: ZOLPIDEM TARTRATE

| Raw name | Count | FM category |
|---|---|---|
| ZOLPIDEM | 1 | Unknown |

All in one category: False

## openfda_grouping: EVOLOCUMAB

| Raw name | Count | FM category |
|---|---|---|
| REPATHA | 20 | REPATHA |

All in one category: True
