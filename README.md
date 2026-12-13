# Qi Flow

**Can you keep a steady rhythm for 60 seconds?** Qi Flow turns a PineaCAM into a motion-controlled game inspired by tai chi. Sweep your hands across the frame to earn Qi. Keep your pace even to raise your Stability score.

Built for OpenBMB PineaCAM (MaixCAM2) with MaixPy. The camera reads motion and the onboard screen shows a live view, countdown and two gauges. Frames stay in memory. The game needs no cloud service and saves no images.

## Try the challenge

1. Place the device on a steady surface with a plain background. Hold still for the first three seconds to calibrate.
2. Move both hands slowly inside the white rectangle. Watch the Qi counter rise.
3. Switch to short bursts, then return to an even rhythm. Compare Stability at both speeds.

**Qi** accumulates at up to 10 points per second from the fraction of changed pixels, adjusted for lighting, background noise and sample interval. The left bar shows earning rate. **Stability** measures how consistent that motion is over the latest 20 samples. It drops to zero when movement stops. Camera shake or other people can influence the score. Both measures are game feedback, not physiological measurements.

## Run without hardware

Test the scoring, timing, camera error handling and launcher recovery with simulated inputs using Python 3.10+.

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m unittest -v test_qi
```

## Run on PineaCAM

The single-file game is [flow.py](flow.py). Run it on the board using MaixVision, or use the optional SSH helper below. The board needs MaixPy and NumPy. The helper additionally requires Bash and OpenSSH on the computer, authorized root access, Python 3, tar and systemd on the device. Start with the device at its home screen.

Replace the placeholder with the Wi-Fi address in Settings → Device Info. Verify the SSH fingerprint with the device owner before accepting it. Exit the first SSH shell when connected.

```sh
export PINEACAM_HOST='YOUR_CAMERA_IP'
ssh "root@$PINEACAM_HOST" exit
bash qi demo
```

The helper creates or reuses a dedicated unencrypted key at ~/.ssh/pinea_qi_ed25519 for automation. Protect this account. Only its public key is appended to the device. Passwords belong only in the local SSH prompt. The helper deploys to /root/pinea-qi-dev-v1. It checks device ownership and pauses only a recognized launcher service with matching hardware handles. A transient service provides timeout and recovery. No changes to boot settings are requested.

| Command | Purpose |
| --- | --- |
| `bash qi setup` | Set up authentication, deploy and inspect |
| `bash qi connect` | Open SSH with the dedicated key |
| `bash qi status` | Inspect hardware owners, software and storage |
| `bash qi deploy` | Transfer the game and its supervisor |
| `bash qi preview` | Deploy and run for 60 seconds |
| `bash qi logs` | Show recent frame counts, scores and errors |
| `bash qi stop` | Request a stop and recover the recorded launcher |

For manual stop, open a second terminal in this directory and set PINEACAM_HOST again. Check the launcher screen and logs after the run. If SSH is denied, verify credentials with the device owner. If ownership cannot be determined, inspect status and return to the home screen before trying again.

## Validation

Four automated tests passed with simulated inputs. Live deployment, camera performance and launcher recovery on physical hardware remain unverified.

[OpenBMB PineaCAM](https://openbmb.cn/docs/en/hardware/pineacam/introduction) · [MaixCAM2 setup](https://wiki.sipeed.com/maixpy/doc/en/README_MaixCAM2.html)
