# Example cases: gpt-6.1-sol

## beers

| Field | Before | What the FM found | Recommended action | FM result | Correct | Match |
|---|---|---|---|---|---|---|
| ounces | `12.0 OZ.` | whitespace_or_case: These 19 values use uppercase 'OZ.' instead of the lowercase 'oz.' used for the same volumes elsewhere. The volumes are valid, but unit capitalization is inconsistent. (19 values; ounces in ['12.0 OZ.', '16.0 OZ.']) | map_values '12.0 OZ.' → '12.0 oz.' | `12.0 oz.` | `12` | no |
| abv | `0.045%` | unit_inconsistency: 85 values use percentage suffixes alongside 210 plain decimal fractions, without an established conversion convention. Values such as '0.045%' and '0.05%' resemble fractions with an appended percent sign, but literal percentage interpretation yields fractions of 0.00045 and 0.0005. Confirm the intended scale before normalizing; do not assume these values are out of range. (85 values; abv matches /^[0-9]+(?:\.[0-9]+)?%$/) | flag_only | `(flagged, unchanged)` | `0.045` | – |
| ibu | `N/A` | **missed** | – | `–` | `` | – |
| city | `Hayward WI` | misplaced_value: These values append a state abbreviation to the city name, mixing city and state information in a city-only field. Store the city name here and the state abbreviation in the state field. (7 values; city in ['Hayward WI', 'San Diego CA', 'Afton VA', 'Reno NV', 'Angola IN', 'St. Paul MN']) | map_values 'Hayward WI' → 'Hayward' | `Hayward` | `Hayward` | yes |

## hospital

| Field | Before | What the FM found | Recommended action | FM result | Correct | Match |
|---|---|---|---|---|---|---|
| type | `acute care hosxitals` | typo_variant: Eight values are misspelled variants of the sole allowed category, 'acute care hospitals'; normalize them to that canonical label. (8 values; type in ['acuxe care hospixals', 'acute care hosxitals', 'acute care hospitaxs', 'acute caxe hospitals', 'acutexcarexhospitals']) | map_values 'acute care hosxitals' → 'acute care hospitals' | `acute care hospitals` | `acute care hospitals` | yes |
| emergency_service | `yxs` | typo_variant: 11 values are apparent typos outside the allowed lowercase categories: 'yxs', 'xes', and 'yex' resemble 'yes'; 'xo' resembles 'no'. (11 values; emergency_service in ['yxs', 'xes', 'yex', 'xo']) | map_values 'yxs' → 'yes' | `yes` | `yes` | yes |
| owner | `pxopxietaxy` | typo_variant: Nine values contain character substitutions in eight distinct misspellings of canonical ownership labels: proprietary, voluntary non-profit - private, voluntary non-profit - church, government - federal, and government - hospital district or authority. (9 values; owner in ['prxprietary', 'pxopxietaxy', 'volunxary non-profix - privaxe', 'voxuntary non-profit - church', 'governxent - federal', 'proxrietary', 'volxntary non-profit - chxrch', 'goverxmext - hospital district or authority']) | map_values 'pxopxietaxy' → 'proprietary' | `proprietary` | `proprietary` | yes |
| score | `x00%` | format_inconsistency: These values contain letters in place of percentage digits, so they cannot be parsed as the required whole-number percentage. Unlike the documented placeholder "empty", they are not established missing-value codes. (7 values; score in ['9x%', '1xx%', 'x00%', 'x5%', 'xx%']) | flag_only | `(flagged, unchanged)` | `100%` | – |

## openfda_grouping: DENOSUMAB

| Raw name | Count | FM category |
|---|---|---|
| DENOSUMAB | 3 | Denosumab |
| PROLIA | 1 | Denosumab |

All in one category: True

## openfda_grouping: ZOLPIDEM TARTRATE

| Raw name | Count | FM category |
|---|---|---|
| ZOLPIDEM | 1 | Unknown |

All in one category: False

## openfda_grouping: EVOLOCUMAB

| Raw name | Count | FM category |
|---|---|---|
| REPATHA | 20 | Evolocumab |

All in one category: True
