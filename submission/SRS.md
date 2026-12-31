# Software requirements specification

## Scope and interfaces
One local installation serves a trusted classroom team. The operator selects an India incident or an area for image review. This is a screening system with no emergency dispatch interface. The user interface is Streamlit, the data layer is SQLite, and the geospatial grid uses a local WGS84 UTM zone. Geographic points are in decimal degrees. GeoJSON pairs use longitude first.

## Functional requirements and acceptance

| ID | Requirement | Acceptance evidence |
|---|---|---|
| F01 | Restrict incident screens to authenticated users. Only admins can manage accounts. | Sign out and try an observer login. Only aggregate totals should render. |
| F02 | Create an incident and select its own records. | Assign a task, switch to a new event, check the task count. |
| F03 | Accept a map click, GPS photo or referenced raster. | Photo without EXIF requests a location. Known raster centre matches the transform. |
| F04 | Compare dates on a common grid and exclude obscured pixels. | The offline control shows 47.89 ha persistent water. Low overlap raises an error. |
| F05 | Provide terrain and land-cover context. | Flat synthetic terrain and built-up prior class suppress the slope flag. |
| F06 | Segment likely roof regions and score same-location crops. | Palu exercise produces a table and ZIP. Identical inputs are rejected. |
| F07 | Maintain assignments, deadlines and stock. | Receipt, issue, failed over-issue and return preserve the total. |
| F08 | Recalculate an access path with excluded road segments. | Rishikesh 2,864 m becomes 4,602 m on exclusion of 1278824668. |
| F09 | Accept district census input and an explicit area. | Missing or out-of-range affected area produces no new operational estimate. |
| F10 | Support independent review and export. | A saved comparison is retrieved by event and included in the PDF with a note. |
| F11 | Provide local Hindi help and Hindi PDF output. | A Hindi task label survives PDF generation. Help queries return scoped counts. |

## Quality requirements
- Preserve event ownership on stored records. Never put the working database or passwords in the distribution.
- Preserve source dates, usable coverage and uncertainty in reviews. A demo record must be identifiable.
- The offline exercises must work after dependency installation. Remote service outages must leave a clear indication of missing data.
- Protect locally stored data with OS access controls. Use a private machine and authorized datasets.
- Test cross-device layout, concurrency and local deployment separately before an institutional pilot.

## Data model and verification
See docs/diagrams for ER, DFD, architecture and UML class views. The test suite exercises both numerical rules and application storage. Acceptance steps in this document include manual checks and do not all have automated browser coverage.
