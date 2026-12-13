# Third-party notices

The three InterSystems products used at runtime (IRIS, Supply Chain Orchestrator and IRIS Business Intelligence) are installed through the organizer’s Community Edition and remain subject to their respective licenses. This repository contains the entrant’s integration code.

The warehouse reference values in `verification/reference-20261211.json` and the KPI test output were derived from the [organizer’s case data](https://github.com/isc-chlangle/sc-developer-contest-setup/tree/90f15b90705043aab2cd79092db925acc3604a62). The dataset copyright and license follow.

MIT License

Copyright (c) 2026 InterSystems Corporation

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

The observed outdoor humidity in `verification/native-http.json` came from [Open-Meteo](https://open-meteo.com/), retrieved for Harrisburg, Pennsylvania, on 4 December 2026. The API response was normalized to a UTC timestamp, a warehouse code and a percent value. The weather data is available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

The Rill project runs in [Rill Developer](https://github.com/rilldata/rill). The screenshot in `verification/backlog.png` shows that external BI tool displaying the organizer's simulated case data. Users install Rill separately.
