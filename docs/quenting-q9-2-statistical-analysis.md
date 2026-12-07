# Quenting Q9.2 — Statistical analysis engine

Status: verified and merged as PR #259; post-merge CI #47863134808 passed all ten jobs. Q9.2 adds pure-Python weighted least-squares analysis and uncertainty-aware exponential decay fitting. Existing Q9.1 templates and Q8 lab execution contracts are unchanged.

## API

- `StatisticalCharacterizationAnalyzer.fit_weighted_linear(x_values, y_values, sigma_y=None, confidence_level=0.95)`
- `StatisticalCharacterizationAnalyzer.fit_exponential_decay(samples, signal_uncertainties=None, confidence_level=0.95)`
- `LinearFit` and `ExponentialDecayStatisticalFit` expose deterministic `as_dict()` representations.
- `StatisticalCharacterizationAnalyzer.compare_constant_and_linear(...)` selects a constant or linear trend using small-sample corrected Akaike information criterion (AICc); it requires at least five observations.

When `sigma_y` is supplied, it is interpreted as a known one-standard-deviation uncertainty for each y observation and weights are (1/\sigma_y^2). For exponential decay, supplied signal uncertainties are propagated into log space as `sigma_signal / signal`. When uncertainties are omitted, equal weights are used and residual variance estimates covariance.

Two-sided confidence intervals use Student-t critical values with residual degrees of freedom. The Student-t quantile and regularized incomplete beta implementation use only the Python standard library. The time-constant interval transforms the slope interval; an upper endpoint is `null` when the slope interval reaches or crosses zero, indicating an unbounded upper time constant.

## Diagnostics

Fit records include weighted R-squared, residual RMS, maximum absolute standardized residual, chi-square, reduced chi-square, sample count, degrees of freedom, confidence level, weighting mode, coefficient standard errors and confidence intervals.

R-squared is a descriptive weighted goodness-of-fit statistic, not proof that the physical model is correct. Residual diagnostics should be inspected for systematic structure, outliers and non-constant variance. The current exponential model is a single exponential with zero baseline, fitted by linear regression in log-signal space; it does not model offsets, multi-exponential decay or correlated noise.

## Provenance and boundaries

The analyzer consumes explicitly supplied data and never runs instruments or relabels synthetic, sandbox or measured observations. The caller remains responsible for preserving dataset classification and source provenance. Weighted uncertainties must be positive standard deviations in the same units as the supplied observations; no automatic unit conversion or uncertainty inference is performed.

## Model selection

The constant-versus-linear comparison uses a Gaussian chi-square score when known standard deviations are supplied, or an estimated-variance likelihood when they are omitted. AICc penalizes the additional slope parameter and small sample sizes. This is a deliberately bounded candidate set, not automatic selection among offset or multi-exponential physical decay models.
