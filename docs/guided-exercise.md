# SkyStrike · Guided exercise

[Setup and project overview](../README.md) · [Open the local dashboard](http://127.0.0.1:5000/)

**Can you restore one flight without affecting the others?** Start with a fresh server and keep all four defense monitors enabled.

1. Choose **Run simulation → Entire fleet → Mixed system failures**. Run the scenario.
2. Select **AAL123**. Open **ADS-B** and check the reported altitude. Restore that system.
3. Select **UAL456**. Open **Flight controls** to inspect the frozen controls. Restore that system.
4. Select **DLH789**. Open **Communications** and check the signal level. Restore that system.

| Checkpoint | Active threats | Healthy systems | Observable result |
| --- | ---: | ---: | --- |
| Start | 0 | 9/9 | All three aircraft show Normal |
| Fleet drill | 3 | 6/9 | AAL123 reports 5,000 ft, UAL456 has frozen controls and DLH789 loses signal |
| Restore ADS-B | 2 | 7/9 | AAL123 returns to 35,000 ft |
| Restore controls | 1 | 8/9 | UAL456 responds again |
| Restore communications | 0 | 9/9 | DLH789 returns to 88% signal |

Open **Analytics**. All three incidents should be detected and resolved. In **Event log**, choose **Threats**, expand an entry to review the monitors that responded and download a CSV of the three incidents.

## Compare detection

Disable **Intrusion detection** and **Backup systems**. Run the same fleet drill again. Data validation will register the altitude anomaly. The frozen controls and lost radio signal will have no monitor responses. Across both runs, four of the six recorded incidents should count as detected.

Use **Reset fleet** to restore the three aircraft and re-enable all monitors. The event log stays available for review.
