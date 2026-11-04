# HLS grid bootstrap for the threshold confidence set — algorithm transcription

**Source.** Hidalgo, J., Lee, J. & Seo, M. H. (2019), "Robust inference for threshold regression models", *Journal of Econometrics* 210(2), 291–309. Page and equation numbers below refer to the published edition (converted from the author-accepted manuscript on 2026-10-28; pages looked up by the author). Equation numbers differ from arXiv:1702.00836v2 by +2 from arXiv (13) onward, because the published Remark 1 numbers three displays (12)–(14) (arXiv (14) = JoE (16), arXiv (16) = JoE (18)).

**Status.** Transcribed by the author and Claude on 2026-08-21, every formula checked against the PDF. Where this project deviates from HLS or resolves an ambiguity in the source, the item is marked **DEVIATION** or **READING** and is an author decision dated 2026-08-21. Companion: Hansen (2000), *Econometrica* 68, 575–603, for the comparison set.

---

## A.1 Model and mapping to the pipeline (p. 292, eq. 1–3)

$$y_t = \beta' x_t + \delta' x_t\, 1\{q_t > \gamma\} + \varepsilon_t, \qquad x_t = (1,\ x_{t2}',\ q_t)',\quad \delta = (\delta_1,\ \delta_2',\ \delta_3)'$$

Indicator is strict: $q_t > \gamma$ (matches `_design_matrix`: `d1 = (q <= gamma)`, `d2 = (q > gamma)`). Abbreviations: $1_t(\gamma) = 1\{q_t > \gamma\}$, $x_t(\gamma) = (x_t',\ x_t' 1_t(\gamma))'$, $\alpha = (\beta', \delta')'$, so $y_t = \alpha' x_t(\gamma) + \varepsilon_t$.

Fully switching: every coefficient may differ across regimes.

**Pipeline mapping.** HLS parametrise "base + difference"; the pipeline parametrises "below + above". Below-regime coefficients $= \beta$; above-regime $= \beta + \delta$. Hence $\delta_\alpha = \alpha_{\text{above}} - \alpha_{\text{below}}$, $\delta_\beta = \beta_{\text{above}} - \beta_{\text{below}}$, $\delta_k = \text{control}_{k,\text{above}} - \text{control}_{k,\text{below}}$. The pipeline design $[d_1, d_2, d_1 q, d_2 q, d_1 X, d_2 X]$ is an exact reparametrisation; SSE at any $\gamma$ is identical.

Objective (eq. 5, p. 293) and concentrated SSE (eq. 6–7):

$$S_n(\theta) = \frac{1}{n}\sum_{t=1}^{n}\bigl(y_t - \alpha' x_t(\gamma)\bigr)^2, \qquad
\hat S_n(\gamma) = \frac{1}{n}\sum_{t=1}^{n}\bigl(y_t - \hat\alpha(\gamma)' x_t(\gamma)\bigr)^2,$$

with $\hat\alpha(\gamma)$ the OLS estimate at fixed $\gamma$. Estimator (eq. 8, p. 293): $\hat\gamma = \arg\min_{\gamma\in\Gamma_n}\hat S_n(\gamma)$, $\hat\alpha = \hat\alpha(\hat\gamma)$.

**Project convention.** The grid $\Gamma_n$ consists of observed $q$ values (Hansen's `cqq` machinery), restricted by the regime floor of 5 % of tracts per side (decision D-B). $\hat\gamma$ is therefore an observed $q$ value; no interval convention for the argmin is needed.

## A.2 CLSE $\tilde\gamma$ (eq. 9, p. 293–294; Assumption C, eq. 10–11)

$$\tilde\theta = (\tilde\alpha', \tilde\gamma)' := \arg\min_{\theta:\ \delta_1 + \delta_3\gamma = 0,\ \delta_2 = 0} S_n(\theta)$$

Continuity at $\gamma$ (the jump at $q = \gamma$ equals $\delta_1 + \delta_3\gamma$ once $\delta_2 = 0$); only the slope on $q$ switches; controls do not switch. Under Assumption C ($\delta_{30} \neq 0$, $\delta_{10} + \delta_{30}\gamma_0 = 0$, $\delta_{20} = 0$) the model reads

$$y_t = x_t'\beta_0 + \delta_{30}\,(q_t - \gamma_0)\,1_t(\gamma_0) + \varepsilon_t.$$

Computation: for each grid $\gamma$, OLS of $y$ on $[x_t,\ (q_t - \gamma)1_t(\gamma)]$; $\tilde\gamma = \arg\min$ SSE. Used in this project only as a comparison point and a mandatory grid point; no inference is drawn from it (Proposition 1 / Theorem 1: $\tilde\gamma$ is $n^{-1/2}$-consistent under a kink, $\hat\gamma$ only $n^{-1/3}$).

## A.3 Statistic, limit distributions, scale (p. 296–297)

Statistic (p. 296):

$$QLR_n(\gamma) = n\,\frac{\hat S_n(\gamma) - \hat S_n(\hat\gamma)}{\hat S_n(\hat\gamma)}.$$

Limit under a kink (Proposition 2, p. 296): $QLR_n \xrightarrow{d} \zeta \max_{g\in\mathbb{R}}\bigl(2W(g) - |g|\bigr)$, $\zeta = \sigma^2(\gamma_0)/\sigma^2$, with $W(g) = B_1(-g)1\{g<0\} + B_2(g)1\{g>0\}$ (Theorem 1).

Limit under Hansen's shrinking jump (eq. 15):

$$QLR_n \xrightarrow{d} \xi \max_{g\in\mathbb{R}}\bigl(2W(g) - |g|\bigr), \qquad
\xi = \frac{E\bigl[(x_t' d\,\varepsilon_t)^2 \mid q_t = \gamma_0\bigr]}{\sigma^2\, E\bigl[(x_t' d)^2 \mid q_t = \gamma_0\bigr]},$$

$d$ the jump vector of Assumption J ($\delta_0 = d\, n^{-\varphi}$, $0 < \varphi < 1/2$). Distribution function $F(z) = (1 - e^{-z/2})^2$; $F^{-1}(s) = -2\ln(1-\sqrt{s})$, so $F^{-1}(0.95) = 7.35$ (Hansen 2000, Table I).

Scale estimator (eq. 16, p. 296), evaluated **once at $\hat\gamma$**:

$$\hat\xi = \frac{\dfrac{1}{n}\displaystyle\sum_{t=1}^{n}(\hat\delta' x_t)^2\,\hat\varepsilon_t^{\,2}\,K\!\left(\frac{q_t - \hat\gamma}{a}\right)}
{S_n(\hat\theta)\,\dfrac{1}{n}\displaystyle\sum_{t=1}^{n}(\hat\delta' x_t)^2\,K\!\left(\frac{q_t - \hat\gamma}{a}\right)},$$

$\hat\varepsilon_t$ the LSE residuals at $\hat\gamma$; $\hat\delta$ the estimated regime difference; $x_t$ the full regressor $(1, x_{t2}', q_t)'$, not $x_t(\gamma)$; $K$ the kernel; $a$ the bandwidth (one $a$); $S_n(\hat\theta) = \hat S_n(\hat\gamma)$ in the denominator.

**Assumption K (p. 296).**
K1 $K$ symmetric, $\kappa_\ell = \int_{-\infty}^{\infty} u^\ell K(u)\,du < C$ for $\ell \le 4$, and $\kappa_2 \neq 0$.
K2 $K$ twice continuously differentiable; $K'(u+w)/K'(u) \to 1$ as $w \to 0$ for $|w/u| \le C$.
K3 $K(u) = \int \phi(v) e^{ivu}\,dv$ with $v\phi(v)$ integrable.
K4 $a^{-3} n^{-1} + a \to 0$, i.e. $a \to 0$ and $n a^3 \to \infty$.
Epanechnikov and Gaussian kernels satisfy K1–K3 (p. 296).

**Why no higher-order kernel (Remark 2, p. 297).** With $\kappa_2 = \kappa_3 = 0$, $\kappa_4 \neq 0$, numerator and denominator of (16) become $\kappa_4\delta_3^2 a^4\,\partial_q^2\bigl(f(0)g_0(0)\bigr)(1+o_p(1))$ and $\kappa_4\delta_3^2 a^4\,\partial_q^2\bigl(f(0)g_0^*(0)\bigr)(1+o_p(1))$ (w.l.o.g. $\gamma_0 = 0$, $\sigma^2 = 1$), where $g_r(q) = E(x_{t2}^r\varepsilon_t^2 \mid q_t = q)$, $g_r^*(q) = E(x_{t2}^r \mid q_t = q)$. Then

$$\hat\xi \xrightarrow{p} \frac{\partial_q^2\bigl[f(q)\,E(\varepsilon_t^2\mid q_t = q)\bigr]_{q=0}}{\partial_q^2 f(q)\big|_{q=0}} \neq \zeta$$

unless $E(\varepsilon_t^2 \mid q_t = \gamma_0) = E(\varepsilon_t^2)$. Under a kink both numerator and denominator of (16) vanish; with $\kappa_2 \neq 0$ the leading terms are of order $a^2$ and their ratio is $\zeta$ (Proposition 3, Lemma 2). Epanechnikov has $\kappa_2 = 1/5$. **Stop condition in the brief: no higher-order kernel, no bias correction via fourth-order kernels.**

**Bandwidth.** HLS use the minimum-MSE bandwidth of Härdle & Linton (1994) (main text, p. 300). **DEVIATION:** this project uses leave-one-out CV per Härdle & Linton (1994) eq. 40, Thm. 5, on the $r_2$ regression; CV grid $c \cdot 2.344\, s_q\, n^{-1/5}$, $c \in [0.1, 5]$, 40 log-spaced points; warn if the CV minimum sits on a $c$-grid edge. Both rules scale as $n^{-1/5}$ and satisfy K4. Consequence: the Monte Carlo validation (A.7) compares two bandwidth rules; if coverage misses the tolerance, the bandwidth rule is the first suspect.

Author clarification 2026-08-21. "The r2 regression" is the Nadaraya–Watson regression of r_{2t} = (delta_hat' x_t)^2 on q_t, i.e. the denominator kernel sum of eq. 16 (notation of Hansen 2000, eq. 10). The leave-one-out CV bandwidth (Härdle & Linton 1994, eq. 40 / Thm. 5) is chosen on this regression only. One bandwidth a results; it is used in numerator and denominator of eq. 16, computed once on the original sample and reused unchanged in every bootstrap draw (STEP 4). The cross-reference to A.9 is no longer needed for this definition.

Author decision 2026-08-21, supersedes the DEVIATION above. The leave-one-out CV rule is withdrawn. Evidence: when $q_t$ is an element of $x_t$, $r_{2t} = (\hat\delta' x_t)^2$ is an exact function of $q_t$ ($R^2 = 1$ on $(1, q, q^2)$ to machine precision; residual $2.13\times10^{-14}$ in B and $1.42\times10^{-14}$ in C, against $R^2 = 0.909$ in A, E3), so CV of a noiseless response drives $a$ to the lower grid edge (argmin at the $c = 0.1$ floor in 68-78 % of replications at $n = 250$-500 over the 40-point grid; $n a^3 \approx 0.123$-$0.161$), violating K4 in practice and breaking the kernel-ratio consistency of $\hat\xi$ under a kink (E1, E4a); the CV bandwidth is not the asymptotic optimum under a jump either (E4b). Replacement: $a = c \cdot 2.344\, s_q\, n^{-1/5}$ with $c = 1$, the Epanechnikov rule-of-thumb scale at its nominal constant, chosen a priori; K4 holds by construction ($a \propto n^{-1/5}$ gives $n a^3 \propto n^{2/5} \to \infty$; measured $n a^3 = 115$-119 at $n = 250$ and 153-157 at $n = 500$). The choice is supported by the bootstrap gate, not by the asymptotic arm: under V1 (A.5), B passes both gate limbs at $c \in \{0.5, 1, 2\}$ (E5) and C passes only at $c = 1$ (E4a); the asymptotic arm matches the published Asym rows best at $c = 2$ in B and is not a gate criterion. $c \in \{0.5, 2\}$ are reported as sensitivity (A.10). The same $a$ is used in numerator and denominator of eq. 16 and in every bootstrap draw. `cv_bandwidth` is retained in `src/analysis/sq2_hls.py`, marked superseded 2026-08-21, and is not called by the production path. Removed on 2026-11-04 (register entry BATCH-D in `docs/decisions_sq1.md`); the git history keeps it.

## A.4 Confidence region by test inversion (p. 297–298)

Asymptotic (Theorem 2, p. 297): $\hat\Gamma_s = \{\gamma\in\Gamma:\ \hat\xi^{-1}QLR_n(\gamma) \le F^{-1}(s)\}$, $P\{\gamma_0\in\hat\Gamma_s\}\to s$ under C or J. This is Hansen's (2000, §4.1) heteroskedasticity-robust region $\hat\Gamma^*$ with $\hat\eta^2$ replaced by $\hat\xi$.

Grid bootstrap (p. 297–298):

$$\hat\Gamma_s^* = \Bigl\{\gamma\in\Gamma:\ \hat\xi(\gamma)^{-1}QLR_n(\gamma) \le F_n^*(s\mid\gamma)\Bigr\},$$

$F_n^*(s\mid\gamma)$ the bootstrap $s$-quantile of the rescaled statistic under $H_0:\gamma_0 = \gamma$. $F_n^*$ is estimated at grid points and linearly interpolated (or kernel-smoothed); $QLR_n(\gamma)$ is interpolated over a finer grid; the set is the $\gamma$-range where the QLR line lies below the bootstrap-quantile line. It may be non-connected (Fig. 1, p. 297–298) and may be open at one end (Sweden, p. 302: $(15.3, \infty)$ at 95 %).

**READING (scale index).** The region formula writes $\hat\xi(\gamma)$. Eq. (16) defines $\hat\xi$ at $\hat\gamma$, and the bootstrap analogue eq. (18) centres $\hat\xi^*$ at $\hat\gamma^*$. The only pairing consistent with (16) and (18) is estimate-to-estimate: one $\hat\xi$ at $\hat\gamma$ in the sample, one $\hat\xi^*$ at $\hat\gamma^*$ per draw. Evaluating the sample scale at each candidate while the bootstrap scale sits at $\hat\gamma^*$ would compare unlike objects. Under $H_0:\gamma_0 = \gamma_j$ both evaluation points are consistent, so the choice is asymptotically immaterial; it is fixed for finite-sample coherence.

## A.5 Bootstrap algorithm for each grid point $\gamma_j$ (Section 4.1, p. 298)

STEP 1 (once per cell). LSE $(\hat\alpha', \hat\gamma)'$ by minimising (5); residuals $\hat\varepsilon_t = y_t - \hat\alpha' x_t(\hat\gamma)$, $t = 1,\dots,n$.

STEP 2. Draw $\{\eta_t\}_{t=1}^n$ i.i.d., mean 0, variance 1, finite fourth moment;

$$y_t^* = \hat\alpha' x_t(\gamma_j) + \hat\varepsilon_t\,\eta_t.$$

$\hat\alpha$ from the $\hat\gamma$ fit (no $\gamma_j$ index); regressors evaluated at the null $\gamma_j$. The resampling imposes the hypothesised $\gamma_j$ and does **not** impose continuity (p. 299, paragraph after Theorem 3).

**Author decision 2026-08-21 (multiplier).** HLS specify $\eta_t$ only by its moments. The word "Gaussian" occurs three times in the paper (asymptotic distribution of $\hat\alpha$; the Gaussian quasi-likelihood ratio; the Gaussian kernel in Assumption K); none refers to the multiplier. This project uses $\eta_t \sim N(0,1)$, the same convention as Stage 1 (Hansen 1996 scheme, `thr_het.R`: `rnorm`), so that both wild bootstraps in the pipeline share one multiplier law. Recorded in the manifest. No claim is made that Gaussian multipliers dominate Rademacher; at $n \approx 23{,}000$ the choice is immaterial for the asymptotics.

STEP 3 (eq. 17). $\hat\theta^* = \arg\min_\theta S_n^*(\theta) := \frac{1}{n}\sum_{t=1}^{n}\bigl(y_t^* - x_t(\gamma)'\alpha\bigr)^2$, a full grid search for $\hat\gamma^*$ in every draw.

STEP 4. 

$$QLR_n^* = n\,\frac{\hat S_n^*(\gamma_j) - \hat S_n^*(\hat\gamma^*)}{\hat S_n^*(\hat\gamma^*)}, \qquad
\hat\xi^* = \frac{\displaystyle\sum_{t=1}^{n}(\hat\delta^{*\prime}x_t)^2\,\hat\varepsilon_t^{*2}\,K\!\left(\frac{q_t - \hat\gamma^*}{a}\right)}
{S_n(\hat\theta^*)\displaystyle\sum_{t=1}^{n}(\hat\delta^{*\prime}x_t)^2\,K\!\left(\frac{q_t - \hat\gamma^*}{a}\right)} \quad\text{(eq. 18)},$$

$\hat S_n^*(\gamma)$ defined as (6) with $y_t^*$ in place of $y_t$. Same $a$ as in the sample; kernel centred at $\hat\gamma^*$. The $1/n$ factors omitted in (18) relative to (16) cancel.

**READING (denominator of eq. 18).** Eq. (18) prints $S_n(\hat\theta^*)$ without a star on $S$ (both JoE and arXiv). The proof of Proposition 4 ($\hat\xi^* - \hat\xi = o_{p^*}(1)$; arXiv appendix B-2.2) also writes $S_n(\hat\theta^*)$ and needs only $S_n(\hat\theta^*) - \sigma^2 = o_{p^*}(1)$, which holds under both readings, so the printed form is not provably a typo. $S_n^*$ is chosen because it is the bootstrap objective (17) at its own minimiser, the exact analogue of $S_n(\hat\theta)$ in (16). (Corrected 2026-10-28; the earlier claim that the literal reading breaks Proposition 4 was too strong.) This project implements $S_n^*(\hat\theta^*) = \hat S_n^*(\hat\gamma^*) = \frac{1}{n}\sum_t\hat\varepsilon_t^{*2}$ with $\hat\varepsilon_t^* = y_t^* - \hat\alpha^{*\prime}x_t(\hat\gamma^*)$, and records this as an author reading.

STEP 5. $F_n^*(s\mid\gamma_j)$ = empirical $s$-quantile of $\hat\xi^{*-1}QLR_n^*$ over $B$ repetitions of STEP 2–4.

Validity: Theorem 3, Proposition 4 and Theorem 4 (p. 299), under kink or shrinking jump.

**Scope of validity (p. 299).** Theorem 3b holds under the shrinking-jump scheme $\delta_0 = d\,n^{-\varphi}$, $0 < \varphi < 1/2$; Theorem 3a under the kink. A fixed-size jump ($\varphi = 0$) is not covered: Seijo & Sen (2011) and Yu (2014) show residual-based bootstraps are inconsistent there, because the limit then depends on the whole conditional law of $\varepsilon_t\eta_t d' x_t$ at $q_t = \gamma_0$, not on a scale factor alone (HLS footnote 4 and online Table 4 give numerical evidence only). The estimated regime differences relative to the outcome scale (10d) are reported beside the set as the empirical counterpart of this assumption.

**DEVIATION (author decision 2026-08-21): STEP 2 generator, variant V1.** $\hat\alpha$ in STEP 2 is re-estimated by LSE with $\gamma$ fixed at the null value $\gamma_j$, while the multiplied residuals remain those of the STEP 1 fit at $\hat\gamma$: $y_t^* = \hat\alpha(\gamma_j)'x_t(\gamma_j) + \hat\varepsilon_t(\hat\gamma)\,\eta_t$. This DEPARTS from the sentence transcribed above ("$\hat\alpha$ from the $\hat\gamma$ fit (no $\gamma_j$ index)"), which is what HLS print; it is adopted on Monte Carlo evidence, not as a reading of the text, and is recorded as a deviation so that any later disagreement with the paper is traceable to this line. Evidence: under $\hat\alpha(\hat\gamma)$ the bootstrap DGP carries the jump fitted at $\hat\gamma$ but imposed at $\gamma_j$, of median size $+0.84$ to $+1.15$ with 5th-95th range $\pm 3$ to $\pm 13$ in B; $\hat\gamma^*$ then lands exactly on $\gamma_j$ in 14-55 % of draws, $F_n^*$ collapses (median $F_n^*(0.90)$ 5.3-7.3 against Hansen's 5.94), and coverage is 0.540-0.817 against published 0.836-0.882 (E2, V0). Under $\hat\alpha(\gamma_j)$ the imposed jump has median $+0.29$ to $+0.39$ and 5th-95th range $\pm 0.4$ to $\pm 1.7$, the pin share falls to 0.019-0.045, and coverage reaches 0.877-0.903 (E2, V1). Re-estimating the residuals at $\gamma_j$ as well (V2) is within Monte Carlo noise of V1 and is NOT adopted. The resampling still imposes the hypothesised $\gamma_j$ and still does not impose continuity.

**Citation of the departed-from text (2026-08-22).** The sentence the V1 deviation departs from is HLS (2019), Section 4.1, STEP 2 (*J. Econometrics* 210(2), p. 298). The bootstrap LSE is eq. (17) and $\hat\xi^*$ is eq. (18), and those two numbers have been checked against the published edition and agree with the numbering used above. PAGINATION NOTE (2026-10-28): every HLS page reference in this file is now published-edition pagination. Equation numbers (6), (10), (12)–(14), (16) and (18) were checked against the published edition on 2026-10-28. The p. 582-584 citations in A.9 are Hansen (2000), *Econometrica* 68(3), and are published-edition pages.

## A.6 Grid and interpolation as HLS implement them

Monte Carlo (p. 300): bootstrap quantiles at 10 equidistant points of the realised support of $q$; $B = 399$; linear interpolation; sample $QLR_n$ at $n/2$ equidistant points after discarding 10 % extreme $q$; set = intersections.

Empirical application (p. 301): bootstrap quantiles at 38 grid points including $\hat\gamma$, $\tilde\gamma$ and equidistant points on the realised support after trimming 7.5 % at each end; sample $QLR_n$ at 73 equidistant points plus $\hat\gamma$, $\tilde\gamma$; $B = 399$; footnote 5: no theoretical guide to the trimming, sensitivity check recommended. Sweden (p. 302): 27 bootstrap points, 54 QLR points, upper bound open.

**This project.** Bootstrap grid $G \ge 38$ including $\hat\gamma$, $\tilde\gamma$ and every local SSE minimum listed in `output/tables/diagnostics/sq2_trim_local_minima.csv` for that outcome (read from the file, never hard-coded); remaining points at quantiles of $q$ within the admissible support; admissible support = regime floor 5 % (D-B) instead of quantile trimming; $QLR_n$ evaluated on the full D-B Stage-2 grid, so no separate interpolation grid is needed; $B = $ `HLS_B_PRIMARY` $= 399$; the set is read off as the $\gamma$-range where $QLR_n(\gamma) \le$ interpolated $F_n^*(0.95\mid\gamma)$; components, width and grid-bound contact reported; an open-ended set (touching the floor) is reported as such. Rationale for $B = 399$, verbatim in the docstring: "HLS §5/§6 use 399; the set interpolates between grid points, so grid density sets the resolution of the set, not $B$; $B$ only sets the precision of the per-point quantile (399 draws place the 95 % quantile at the 380th order statistic)." 10b sensitivity: one cell (CDI / FIAR / censoring_controls) with $B = 999$.

Author decision 2026-08-21 (grid vs admissible support). The bootstrap grid lives on the same admissible support as the production estimator (regime floor MIN_REGIME_FRAC = 0.05, decision 1b).
Source of mandatory points (supersedes the reference to sq2_trim_local_minima.csv in the paragraph above for the purpose of the bootstrap grid). For every cell (outcome, threshold variable, specification), the mandatory points are gamma_hat, gamma_tilde, and local minima of that cell's own Stage-2 SSE profile on the D-B grid within the admissible support, selected as follows: all strict local minima (SSE lower than at both neighbouring grid points) are first collapsed to one per reference-grid cell (the lowest SSE in that cell); the ten lowest-SSE survivors are the mandatory local minima; gamma_hat is recorded once, as kind gamma_hat. They are written, never hard-coded, to output/tables/diagnostics/sq2_hls_mandatory_points.csv (threshold_variable, outcome, specification, gamma, sse, kind in {gamma_hat, gamma_tilde, local_min}, rank, n_collapsed) and read from there by the grid builder; the local-minimum routine is one function for all twelve cells. sq2_trim_local_minima.csv remains the record that CER's global SSE minimum lies outside the admissible support (trim diagnostic artefact, commit 5ffc376) and is cited in the text, not used in the grid. Under this source, rule (i) cannot drop any point; mandatory_points_dropped is kept and must be empty, asserted in Part B.
Rules, applied in this order per cell:
(i) Mandatory points outside the admissible support are NOT included. Their count and locations are recorded in the new set-table column mandatory_points_dropped (list of gamma values; empty list if none).
(ii) The reference grid is the set of 38 quantiles of q at equally spaced probability levels within the admissible support, both support boundaries included. Mandatory points that fall between the same two adjacent reference-grid points are merged into the one with the lowest SSE as listed in sq2_hls_mandatory_points.csv; the number of points removed by merging is recorded in mandatory_points_merged. gamma_hat and gamma_tilde are never removed by (ii).
(iii) The bootstrap grid is the reference grid plus the mandatory points surviving (i) and (ii); hence G >= 38.
Rationale: a bootstrap point outside the floor would test a threshold the production estimator (D-B) cannot estimate by definition; the ten DII minima within 9e-5 are one valley, not ten.

**Status 2026-10-30.** Four statements in this section no longer describe the code. The 10b sensitivity with $B = 999$ was dropped in CL-5.11; 10b computes no HLS set. The comment at `HLS_B_PRIMARY` in `src/analysis/sq2_hls.py` now reads that with 399 valid draws `np.quantile` interpolates the 95 % quantile just above the 379th order statistic (0-based position 378.1), not "at the 380th". The mandatory points are written to `output/tables/sq2/diagnostics/hls_mandatory_points/sq2_hls_mandatory_points.csv`. `sq2_trim_local_minima.csv` was deleted with the trim diagnostic in CL-5.3; the finding it recorded is in docs/decisions_sq2.md, D-B.

**Bootstrap grid at production scale (E7, 2026-08-22).** At $n \approx 23{,}000$ the HLS 10-point equidistant convention resolves the confidence set too coarsely to be usable: the median 95 % set is narrower than a sixth of one grid interval, and coverage collapses. Setting C, $c = 1$, $R = 200$, three grids evaluated on the SAME replications:

| grid | $G$ | coverage .90/.95/.99 | signed vs nominal | median width | grid spacing | width / spacing |
|---|---|---|---|---|---|---|
| G0: 10 equidistant (HLS) | 10 | 0.620 / 0.765 / 0.920 | -0.280 / -0.185 / -0.070 | 0.0347 | 0.2847 | 0.12 |
| G1: G0 plus $\hat\gamma$ | 11 | 0.835 / 0.885 / 0.970 | -0.065 / -0.065 / -0.020 | 0.0466 | 0.2562 | 0.18 |
| G2: the A.6 production grid | 49 | 0.840 / 0.915 / 0.975 | -0.060 / -0.035 / -0.015 | 0.0480 | 0.0534 | 0.91 |

G0 reproduces the D-run row (0.650 / 0.760 / 0.920) within Monte Carlo noise; the s.e. of the difference between two independent $R = 200$ estimates at $p \approx 0.65$ is $\approx 0.048$. Adding the single point $\hat\gamma$ moves $\zeta = 0.90$ coverage by $+0.215$.

**Author decision 2026-08-22.** The bootstrap grid MUST include $\hat\gamma$. The A.6 production grid is adopted for all production cells and for the large-n designs. The HLS 10-point convention is retained only as the A.7 comparison row. The residual under-coverage of G2 is recorded in A.10 as a limitation.

## A.7 Monte Carlo designs for validation (Section 5, p. 299–301)

$$\text{A: } y_t = 2 + 3x_t + \delta\,x_t\,1\{q_t > \gamma_0\} + \varepsilon_t \qquad
\text{B: } y_t = 2 + 3q_t + \delta\,q_t\,1\{q_t > \gamma_0\} + \varepsilon_t \qquad
\text{C: } y_t = 2 + 3q_t + \delta\,(q_t - \gamma_0)\,1\{q_t > \gamma_0\} + \varepsilon_t$$

Errors: $\varepsilon_t = |q_t|\,e_t$ with $\{e_t\}_{t\ge1}$, $\{q_t\}_{t\ge1}$ mutually independent i.i.d. normal with unit variance, so $E(\varepsilon_t^2\mid q_t) = q_t^2$. A: $x_t \sim N(2,1)$ independent; $Eq_t = 2$. B: same $e_t, q_t$ as A. A, B: $\gamma_0 = 2$ (median of $q$) or $2.674$ (third quartile). C: $\gamma_0 = 0$; $Eq_t = 0$ (median) or $-0.674$ (third quartile).

Jump size (p. 299–300): A, B: $\delta = n^{-\varphi}\sqrt{10}/4$; $\varphi = 1/4$: $0.25,\ 0.1988,\ 0.1672$; $\varphi = 1/8$: $0.4446,\ 0.3965,\ 0.3636$ for $n = 100, 250, 500$ (the code asserts these six literals against the formula). C: $\delta = 2$.

Estimation grid in the MC (p. 299): 10 % extreme $q$ discarded, $n/2$ equidistant points.

Coverage protocol (p. 300): 1,000 iterations; 10 bootstrap grid points; $B = 399$; $QLR$ at $n/2$ points after 10 % trimming. Size protocol: 10,000 iterations with warp-speed (one bootstrap per iteration; Giacomini, Politis & White 2013); not replicated here. Scale estimate in the MC: Epanechnikov kernel, minimum-MSE bandwidth (Härdle & Linton 1994), main text p. 300.

**Validation targets** (bootstrap coverage rows; Tables 1 and 2 p. 300, 3 p. 301; each cell $\zeta = 0.90 / 0.95 / 0.99$; checked cell by cell by the author on 2026-08-21):

Table 1 (A, $q_t \ne x_t$):

| $\varphi$ | $\gamma_0$ | $n=100$ | $n=250$ | $n=500$ |
|---|---|---|---|---|
| 1/4 | median | 0.756 / 0.833 / 0.928 | 0.810 / 0.880 / 0.959 | 0.840 / 0.910 / 0.969 |
| 1/4 | 3rd quartile | 0.783 / 0.859 / 0.935 | 0.826 / 0.892 / 0.965 | 0.852 / 0.915 / 0.980 |
| 1/8 | median | 0.791 / 0.858 / 0.936 | 0.846 / 0.907 / 0.968 | 0.881 / 0.930 / 0.980 |
| 1/8 | 3rd quartile | 0.792 / 0.859 / 0.938 | 0.827 / 0.900 / 0.963 | 0.871 / 0.917 / 0.972 |

Table 2 (B, $q_t = x_t$):

| $\varphi$ | $\gamma_0$ | $n=100$ | $n=250$ | $n=500$ |
|---|---|---|---|---|
| 1/4 | median | 0.770 / 0.853 / 0.946 | 0.836 / 0.894 / 0.972 | 0.866 / 0.924 / 0.982 |
| 1/4 | 3rd quartile | 0.868 / 0.932 / 0.975 | 0.882 / 0.943 / 0.984 | 0.878 / 0.943 / 0.980 |
| 1/8 | median | 0.797 / 0.878 / 0.950 | 0.871 / 0.917 / 0.981 | 0.904 / 0.945 / 0.990 |
| 1/8 | 3rd quartile | 0.886 / 0.936 / 0.984 | 0.891 / 0.946 / 0.984 | 0.888 / 0.943 / 0.980 |

Table 3 (C, kink, $\delta = 2$):

| $\gamma_0$ | $n=100$ | $n=250$ | $n=500$ |
|---|---|---|---|
| median | 0.768 / 0.817 / 0.905 | 0.854 / 0.918 / 0.979 | 0.805 / 0.889 / 0.975 |
| 3rd quartile | 0.828 / 0.880 / 0.954 | 0.894 / 0.949 / 0.981 | 0.877 / 0.943 / 0.984 |

Note: C/median at $n = 500$ is lower than at $n = 250$ (0.889 vs 0.918). This is Monte Carlo noise plus the bandwidth effect, not a monotonicity error; it must not be read as a defect.

**This project (author decision 2026-08-21).** Coverage only; $R = 1{,}000$ replications (matches HLS; MC standard error at 0.95 $\approx 0.007$); tolerance $\pm 0.02$ around the published bootstrap coverage values (about two standard errors of the difference between two independent 1,000-replication estimates); every Table-1/2/3 bootstrap coverage cell for $n = 250$ and $500$ must pass (n = 100 reported, not gated); plus one declared Setting-C design at $n \approx 23{,}000$ with $R = 200$, reported without gate. If the gate fails, the bandwidth rule (CV vs min-MSE) is the first suspect.

Author decision 2026-08-21 (estimated design per setting; not stated in HLS §5). B and C: x_t = (1, q_t)', all coefficients switch (eq. 2). A: x_t = (1, x_t)', all coefficients switch, following Hansen (2000, §4.2); q_t is not a regressor in the Table 1 design. Evidence: the asymptotic arm reproduces Table 1 Asym to |d| ≤ 0.021 in all four phi = 1/4 cells under (1, x) (E6) and misses by 0.057–0.174 under (1, x, q) (E4c). Ungated supplement: Setting A estimated with (1, x, q), all switching (threshold variable as regressor plus a further regressor, the production structure), under V1 and c = 1 covers gamma_0 below nominal at n = 250–500 (mean −0.034, E6); this design is run at n = 2,000 / 5,000 (R = 300) and n ≈ 23,000 (R = 200), phi = 1/8, third quartile, reported against nominal and carried into A.10 and the Methods chapter as a limitation.

**Gate (author decision 2026-08-21, fixed before any gated cell was run; supersedes the tolerance sentence above).** Limb (i), GLOBAL: no gated cell with $|d| > 0.04$ at any $\zeta$. Limb (ii), PER DESIGN A, B, C separately: mean signed deviation within $\pm 0.01$. Pooling across designs is not admissible because opposite-signed biases cancel - in E2 the pooled mean was $-0.010$ (nominally passing) while B stood at $+0.023$ and C at $-0.043$, both failing. The $\pm 0.02$ band is retained as a per-cell FLAG reported in the coverage table, not as a gate. Rationale: the published values are themselves $R = 1{,}000$ estimates, so the difference of two independent $R = 1{,}000$ estimates has s.e. $\approx 0.018$; a $\pm 0.02$ gate would fail about one comparison in four for a correct implementation.

**Validation outcome and documented exception (author, 2026-08-22).** Setting A: no further changes; c = 1, V1 and N(0,1) multipliers stand. A's deviation is recorded as a documented conservative exception: one-signed over-coverage, mean +0.018 and max 0.044 over the 24 gated comparisons, confined to n = 250 in both placements (mean +0.0270 there, against +0.0095 at n = 500, which is inside limb (ii)); all three breaches of 0.04 occur at phi = 1/4, whose mean is +0.0215 against +0.0150 for phi = 1/8. Under the adopted configuration the third-quartile cells reproduce Table 1 to max 0.020 (E9, V1/normal); the literal STEP 2 reproduces them to max 0.011 but misses the median cells by -0.038 on average (E9, V0/normal). Bandwidth (E8) and STEP 2 variant and multiplier law (E9) were tested and cleared as drivers. Gate outcome: B and C pass both limbs; A fails limb (i) by 0.004 and limb (ii) by 0.008, in the conservative direction; 57 of 60 gated comparisons within 0.04. The D-run artefact is the validation record; no re-run.

Supporting evidence. E8 (bandwidth constant, R = 1,000): no common c passes all three designs. A's mean signed moves only +0.0215 -> +0.0189 -> +0.0167 across c = 1 / 1.5 / 2 (a twofold change in c, $n a^3$ from ~117 to ~930 at n = 250) and its max |d| does not improve (0.044 / 0.040 / 0.045), while C degrades from +0.0073 to +0.0148 to +0.0164 and breaches limb (i) at c = 1.5. E9 (STEP 2 variant and multiplier, R = 1,000): V0 and V1 miss in opposite directions by almost the same magnitude (-0.0174 and +0.0171); Rademacher multipliers move A further out under both (-0.0242, +0.0317), leave B unchanged in status (+0.0059 -> -0.0042, both passing) and break C (+0.0073 -> -0.0106, passing to failing). No cell of the 2x2 grid closes A without breaking B or C.

## A.8 Second threshold (Section 6, p. 301–302)

HLS apply Hansen's (1996) existence test separately to the sub-samples below and above $\hat\gamma$ (1,000 bootstraps). The project's decision 10 (upper regime only, one test) follows this pattern; later brief.

## A.9 Comparison with Hansen (2000)

| Element | Hansen (2000) | HLS (2019) | Status |
|---|---|---|---|
| Statistic | $LR_n(\gamma)$, §3.3 p. 582 | $QLR_n(\gamma)$, p. 296 | identical |
| Limit under jump | Thm. 2 p. 582: $\eta^2\xi$, $\eta^2 = c'Vc/(\sigma^2 c'Dc)$ | eq. 15 | identical |
| Limit under kink | not covered | Prop. 2: scale $\zeta$ | new |
| Scale estimator, form | eq. 10 p. 583: $\eta^2 = E(r_{1i}\mid q_i=\gamma_0)/E(r_{2i}\mid q_i=\gamma_0)$ with $r_{1i} = (\delta_n'x_i)^2 e_i^2/\sigma^2$, $r_{2i} = (\delta_n'x_i)^2$; sample version with $\hat\sigma^2$ inside $\hat r_{1i}$ | eq. 16: $\sigma^2$ appears as $S_n(\hat\theta)$ in the denominator | algebraically identical |
| Scale, variant A | quadratic regression of $\hat r_{ji}$ on $1, q, q^2$ (p. 583) = project `ETA_NONPAR_PRIMARY = 1` | not covered by Assumption K | Hansen only; fails with $g \le 0$ when the parabola turns negative at $\hat\gamma$ |
| Scale, variant B (kernel) | Nadaraya–Watson, $K_h(\hat\gamma - q_i) = h^{-1}K((\hat\gamma - q_i)/h)$, Epanechnikov $K(u) = \tfrac{3}{4}(1-u^2)1\{\lvert u\rvert \le 1\}$, min-MSE bandwidth (Härdle & Linton 1994), p. 583 | same estimator ($h^{-1}$ cancels), plus Assumption K | same formula, new conditions (second-order kernel, rate K4), needed only under a kink |
| Region, asymptotic | $\hat\Gamma^* = \{\gamma: LR_n/\hat\eta^2 \le c\}$, §4.1 p. 584 | Thm. 2 | identical |
| Critical value | flat, Table I (7.35) | grid bootstrap per $\gamma_j$ | new |
| Fixed jump | Thm. 3 p. 584: conservative under iid Gaussian errors | not covered (p. 299) | both incomplete |
| CLSE $\tilde\gamma$ | not in Hansen (2000) | eq. 9, grid point only | new |
| Grid trimming | 15 % in code (not in paper) | 7.5 % in application, no theory | both ad hoc; project uses regime floor 5 % |

## A.10 Items the agent must not resolve alone

- Any conflict between this transcription and the agent's reading of Hansen's R code: report, do not reconcile.
- Any CV bandwidth at the $c$-grid edge in a production cell: report before use.
- Any cell where $\tilde\gamma$ falls outside the admissible support: report; do not clip.
- Any temptation to use a higher-order kernel or to "fix" a negative $\hat\xi$: stop and report.

- **Added 2026-08-22, to be reported in Part C.** (1) Residual under-coverage of the adopted production grid in the kink design with zero noise at the threshold: -0.060 / -0.035 / -0.015 at $n \approx 23{,}000$, $R = 200$ (E7, grid G2). Setting C has $\xi = 0$ by construction at $\gamma_0$, so this is the least favourable case for the scale estimator and is not representative of the production cells. (2) The setting-A documented exception recorded in A.7: one-signed over-coverage at n = 250, mean +0.018, max 0.044, in the conservative direction. Both are reported beside the sets, not corrected.
