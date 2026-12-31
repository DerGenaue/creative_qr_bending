# Phone tests

`phone_tests.csv`: one person, one phone, codes shown on one monitor.

| column | meaning |
|---|---|
| round | 1 and 2: counted tries. recording: a screen recording of the app. binary eye: a separate short test |
| code, size | name of the artwork; large = 465 px wide on the web page, small = 230 px |
| app | QR Scanner (PFA), camera app or Binary Eye |
| tries | empty if not counted |
| reads | tries that gave the right address at the usual distance |
| reads_closer | further tries that only worked after moving the phone closer; empty if not noted |
| seconds | median time of the reads, empty if not noted |

A number behind the name is a later version of the same artwork. Three tries per code is little:
the same picture (mountain, large) read 0 of 3 times in round 1 and 3 of 3 in round 2.
