# Input contract v1

Obtain the [BTS reporting carrier table](https://transtats.bts.gov/Fields.asp?gnoyr_VQ=FGJ) for January, February and March 2025. Place the original monthly ZIPs in `data/BTS/` with names `On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2025_M.zip` for M = 1, 2, 3. The local airport reference at `data/Others/airports.csv` needs iata, icao, lid and tz fields. Its exact edition, acquisition date and reuse conditions are unresolved. Record input digests locally. Do not redistribute sources.

Check the [2025 reporting directive](https://www.bts.gov/explore-topics-and-geography/modes/aviation/number-39-technical-directive-reporting-time) alongside each embedded field dictionary. Service date and local gate clocks differ from UTC instants. Carrier, flight number, tail and airport codes are strings. Signed departure and arrival deviations are minutes. An eligible gate departure can precede a diversion. Report cancellation and diversion exclusions separately.
