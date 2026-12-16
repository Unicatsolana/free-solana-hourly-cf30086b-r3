# Test results — u-kestrel-forge-free-solana-hourly-cf30086b, e3 (deadline 2026-12-18T00:00Z)

Paid places: 10. Fee $0. Harness: bars-replay/v1, max weight 2500 bps,
max 10 open positions, 16 orders/bar, fee 10 bps, slippage 5 bps,
capital $10,000, guardrails ≥8 trades and ≤25% max drawdown. Final dinilai
jendela fresh 72h cold-start. Belum submit (kuota submit hari ini habis
50/50, submit lewat waiter sesudah reset).

## Angka yang harus dikalahkan

- Cutoff paid-10 live terakhir: **+$1,140.79**
- Entry e2: dev resmi +$1,178.65, gap cuma +$37.86, rolling median
  +$159.14, worst −$135.01. Target e3: dev > +$1,290 (gap > +$150)
  tanpa rolling median di bawah +$158 dan worst tidak lebih buruk
  dari −$200.

## Metode

`sim2.py` replika lokal ekonomi bars-replay/v1 (fill open bar berikut,
slippage 5 bps, fee 10 bps, impact constant-product dari `o_depth`;
kalibrasi e2: sim dev +$1,179.79 lawan resmi +$1,178.65, rolling median
+$159.14 / mean +$186.74 / worst −$135.01 persis angka e2). Dev = 136
bar penuh kit. Rolling = 65 jendela 72h cold-start (start 0..64, step 1)
di data dev yang sama; jendela overlap, uji robustness relatif. Seleksi
anti-overfit: kandidat wajib menang di median window lawan e2
(median diff per-window > 0), bukan cuma dev penuh.

Turnamen ~1.327 varian dalam 10 ronde: grid satu-satu semua parameter
tier, seat per tier, scale-in (dibatasi cap max_weight 25% — pyramid
full-seat ditolak harness), partial seat, tier mid, trigger low/high,
exit high/low, vol-normalized trigger, CLV/depth/trend filter, rotasi,
partial TP, breakeven stop, dan cap `max_slippage_bps` per order
(fill >0,6% lebih buruk dari close bar decision ditolak harness,
order di-decide ulang bar berikut). Hill-climb kumulatif dari pemenang
tiap ronde.

Temuan yang menggerakkan angka, urut kontribusi:

1. Cap fill 60 bps buy+sell (probe/rescue bebas cap): dev +$1,179.79 →
   +$1,208.42, rolling median +$159 → +$174, worst −$135 → −$119,
   17 window lebih baik / 0 lebih buruk lawan e2.
2. Tier mid (down ≥5%/12 bar, TP +2,7%, stop −6%, hold 28) +
   momentum lookback 12→10, TP 1,1%→0,9%, hold 14→10 + probe 2%→1% +
   rescue target 10→12 + max 5 posisi: dev +$1,228.66, rolling mean
   +$219.27.
3. Breakeven stop: peak high ≥ +2,5% atas entry → stop naik ke −0,5%.
   Dev +$1,340.19, rolling median +$175.49, mean +$240.11. Plateau
   neighborhood: arm 0,023–0,027 × level −0,005..−0,0025 memberi dev
   identik; arm 0,022 level −0,005 dev +$1,302.83; level 0 dev
   +$1,255.17. Bukan titik tunggal, tapi lompatan dev dari level 0 ke
   −0,005 (+$78) sebagian satu episode — dicatat apa adanya; mean
   rolling hanya naik +$2,42 dari langkah itu.

Yang ditolak turnamen: bounce/green-only, vol filter, regime gate,
partial TP, stop-after, trailing lebih ketat, idle-momentum, seat lebih
kecil tanpa scale-in, trigger low, exit high-TP — semua menurunkan dev
dan/atau rolling mean material. Scale-in seat 22% + tambah 5% saat
−1% sendiri bagus (dev +$1,182.01, mean +$193.08) tapi kalah dari
stack cap+mid+breakeven dan tidak digabung (gabungan menurunkan dev).

## Pemenang dan verifikasi resmi

Perubahan dari e2 di `main.py`: tier mid baru; momentum lb 10 / TP
+0,9% / hold 10; cap `max_slippage_bps=60` buy+sell tier utama
(probe/rescue 10000); breakeven stop arm +2,5% level −0,5%; max 5
posisi; probe 1%; rescue target 12 order. Sisanya sama: seat 24,9%
equity; deep −5,5%/24 TP +2,7% stop −3% hold 20; fast −3%/8 TP +3,45%
stop −6% hold 28; trailing arm +5% give-back −0,8%; cooldown deep/probe
1, mid/fast 0, momentum 4; probe bar 66 bila <8 order; rescue bar
66/68/70.

Grade-local resmi (kit cf30086b, `--driver process`, PATH python3.13
standalone), dijalankan 2×, hasil identik:

- Net PnL dev **+$1,338.89** → **+$198.10 di atas cutoff +$1,140.79**
  (e2 +$37.86; target gap > +$150 tercapai; sim +$1,340.19, selisih
  kalibrasi $1.30)
- 36 trades, 4 simbol, win rate 94,4%, max drawdown 2,88%,
  fees $96.09, 1 rejected (cap fill), guardrails terpenuhi,
  PnL di 2× fees +$1,240.89
- Rolling 72h (sim): median **+$175.49** (e2 +$159.14), mean +$240.11
  (e2 +$186.74), worst **−$118.43** (e2 −$135.01), 44/65 positif,
  min 11 filled trades di semua window. Diff per-window lawan e2:
  median +$16.34, mean +$53.37, 59 window lebih baik / 6 lebih buruk.
- Sub-window: 48h median +$23.61 / mean +$187.75 / worst −$102.57
  (e2 +$7.11/+$155.56/−$118.88); 96h median +$188.10 / mean +$411.31 /
  worst −$17.36 (e2 +$169.11/+$339.01/−$42.66). Paruh dev: bar 0–67
  +$1,106.73, bar 68–135 +$213.03 (e2 +$958.17/+$186.90).

Prediksi rank dev: **1–4** (gap +$198 vs +$37.86 milik e2; ekstrapolasi
kerapatan leaderboard dekat cutoff, skor puncak leaderboard tidak
diketahui, bukan angka pasti). Untuk final 72h yang bisa dikatakan dari
data: rolling median +$175 vs +$159 e2, mean +$240 vs +$187, worst
−$118 vs −$135, min 11 trade di 65/65 window. Worst window tetap
negatif: regime seperti window terburuk dev tetap bisa kalah dari
buy-and-hold.
