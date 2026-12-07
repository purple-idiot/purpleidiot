"""Q9.2 statistical fitting, uncertainty and diagnostics.

Pure-Python weighted least squares and exponential-decay analysis. Confidence
intervals use Student-t critical values. No optional numerical dependency is
required, and fit outputs describe the supplied data only.
"""
import math
from dataclasses import dataclass

from .characterization import DecaySample


STATISTICAL_ANALYSIS_SCHEMA_VERSION = "1.0"


def _finite(value, name):
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value)):
        raise ValueError("{} must be a finite number".format(name))
    return float(value)


def _confidence(value):
    value = _finite(value, "confidence_level")
    if not 0.0 < value < 1.0:
        raise ValueError("confidence_level must be between zero and one")
    return value


def _beta_continued_fraction(a, b, x):
    """Evaluate the incomplete-beta continued fraction (Numerical Recipes)."""
    max_iterations = 200
    epsilon = 3.0e-14
    tiny = 1.0e-300
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < tiny:
        d = tiny
    d = 1.0 / d
    result = d
    for iteration in range(1, max_iterations + 1):
        m2 = 2 * iteration
        aa = iteration * (b - iteration) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        result *= d * c
        aa = -(a + iteration) * (qab + iteration) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        delta = d * c
        result *= delta
        if abs(delta - 1.0) < epsilon:
            return result
    raise ArithmeticError("incomplete beta continued fraction did not converge")


def _regularized_beta(x, a, b):
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    factor = math.exp(
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
        + a * math.log(x) + b * math.log1p(-x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return factor * _beta_continued_fraction(a, b, x) / a
    return 1.0 - factor * _beta_continued_fraction(b, a, 1.0 - x) / b


def _student_t_critical(confidence_level, degrees_of_freedom):
    """Two-sided Student-t quantile using regularized incomplete beta."""
    tail = (1.0 - confidence_level) / 2.0
    a = degrees_of_freedom / 2.0
    b = 0.5

    def cdf_positive(value):
        x = degrees_of_freedom / (degrees_of_freedom + value * value)
        return 1.0 - 0.5 * _regularized_beta(x, a, b)

    low, high = 0.0, 1.0
    while cdf_positive(high) < 1.0 - tail:
        high *= 2.0
        if high > 1.0e8:
            raise ArithmeticError("Student-t quantile could not be bounded")
    target = 1.0 - tail
    for _ in range(100):
        middle = (low + high) / 2.0
        if cdf_positive(middle) < target:
            low = middle
        else:
            high = middle
    return (low + high) / 2.0


@dataclass(frozen=True)
class LinearFit:
    slope: float
    intercept: float
    slope_standard_error: float
    intercept_standard_error: float
    slope_confidence_interval: tuple
    intercept_confidence_interval: tuple
    r_squared: float
    residual_rms: float
    max_abs_standardized_residual: float
    chi_square: float
    reduced_chi_square: float
    sample_count: int
    degrees_of_freedom: int
    confidence_level: float
    weighting: str
    model: str = "weighted_linear"

    def as_dict(self):
        return {
            "model": self.model,
            "slope": self.slope,
            "intercept": self.intercept,
            "slope_standard_error": self.slope_standard_error,
            "intercept_standard_error": self.intercept_standard_error,
            "slope_confidence_interval": list(self.slope_confidence_interval),
            "intercept_confidence_interval": list(self.intercept_confidence_interval),
            "r_squared": self.r_squared,
            "residual_rms": self.residual_rms,
            "max_abs_standardized_residual": self.max_abs_standardized_residual,
            "chi_square": self.chi_square,
            "reduced_chi_square": self.reduced_chi_square,
            "sample_count": self.sample_count,
            "degrees_of_freedom": self.degrees_of_freedom,
            "confidence_level": self.confidence_level,
            "weighting": self.weighting,
        }


@dataclass(frozen=True)
class ExponentialDecayStatisticalFit:
    time_constant_us: float
    amplitude: float
    intercept: float
    slope: float
    time_constant_standard_error_us: float
    time_constant_confidence_interval_us: tuple
    r_squared: float
    residual_rms: float
    max_abs_standardized_residual: float
    chi_square: float
    reduced_chi_square: float
    sample_count: int
    degrees_of_freedom: int
    confidence_level: float
    weighting: str
    model: str = "single_exponential_zero_offset_log_linear"

    def as_dict(self):
        return {
            "model": self.model,
            "time_constant_us": self.time_constant_us,
            "amplitude": self.amplitude,
            "intercept": self.intercept,
            "slope": self.slope,
            "time_constant_standard_error_us": self.time_constant_standard_error_us,
            "time_constant_confidence_interval_us": list(self.time_constant_confidence_interval_us),
            "r_squared": self.r_squared,
            "residual_rms": self.residual_rms,
            "max_abs_standardized_residual": self.max_abs_standardized_residual,
            "chi_square": self.chi_square,
            "reduced_chi_square": self.reduced_chi_square,
            "sample_count": self.sample_count,
            "degrees_of_freedom": self.degrees_of_freedom,
            "confidence_level": self.confidence_level,
            "weighting": self.weighting,
        }


@dataclass(frozen=True)
class LinearModelSelection:
    selected_model: str
    constant_aicc: float
    linear_aicc: float
    delta_aicc: float
    weighting: str
    sample_count: int

    def as_dict(self):
        return {
            "selected_model": self.selected_model,
            "constant_aicc": self.constant_aicc,
            "linear_aicc": self.linear_aicc,
            "delta_aicc": self.delta_aicc,
            "weighting": self.weighting,
            "sample_count": self.sample_count,
        }


class StatisticalCharacterizationAnalyzer:
    """Weighted least-squares analysis with explicit assumptions and diagnostics."""

    def fit_weighted_linear(self, x_values, y_values, sigma_y=None,
                            confidence_level=0.95):
        xs = tuple(_finite(value, "x value") for value in x_values)
        ys = tuple(_finite(value, "y value") for value in y_values)
        confidence = _confidence(confidence_level)
        if len(xs) != len(ys):
            raise ValueError("x_values and y_values must have equal lengths")
        if len(xs) < 3:
            raise ValueError("at least three observations are required")
        if sigma_y is None:
            sigmas = None
            weights = [1.0] * len(xs)
            weighting = "unweighted"
        else:
            sigmas = tuple(_finite(value, "sigma_y") for value in sigma_y)
            if len(sigmas) != len(xs):
                raise ValueError("sigma_y must match the observation count")
            if any(value <= 0 for value in sigmas):
                raise ValueError("sigma_y values must be positive")
            weights = [1.0 / (value * value) for value in sigmas]
            weighting = "known_standard_deviation"

        sw = sum(weights)
        mean_x = sum(w * x for w, x in zip(weights, xs)) / sw
        mean_y = sum(w * y for w, y in zip(weights, ys)) / sw
        sxx = sum(w * (x - mean_x) ** 2 for w, x in zip(weights, xs))
        if sxx <= 0.0:
            raise ValueError("x_values must not all be identical")
        slope = sum(w * (x - mean_x) * (y - mean_y)
                    for w, x, y in zip(weights, xs, ys)) / sxx
        intercept = mean_y - slope * mean_x
        residuals = [y - (intercept + slope * x) for x, y in zip(xs, ys)]
        chi_square = sum(w * residual * residual
                         for w, residual in zip(weights, residuals))
        dof = len(xs) - 2
        if sigmas is None:
            variance = chi_square / dof
            covariance_scale = variance
        else:
            covariance_scale = 1.0
        slope_se = math.sqrt(max(0.0, covariance_scale / sxx))
        intercept_se = math.sqrt(max(
            0.0, covariance_scale * (1.0 / sw + mean_x * mean_x / sxx)
        ))
        critical = _student_t_critical(confidence, dof)
        weighted_total = sum(w * (y - mean_y) ** 2 for w, y in zip(weights, ys))
        r_squared = 1.0 if weighted_total == 0.0 and chi_square == 0.0 else (
            0.0 if weighted_total == 0.0 else max(0.0, 1.0 - chi_square / weighted_total)
        )
        standardized = [
            abs(residual / sigma) if sigmas is not None
            else (abs(residual) / math.sqrt(variance) if variance > 0.0 else 0.0)
            for residual, sigma in zip(residuals, sigmas or [1.0] * len(residuals))
        ]
        return LinearFit(
            slope=slope,
            intercept=intercept,
            slope_standard_error=slope_se,
            intercept_standard_error=intercept_se,
            slope_confidence_interval=(slope - critical * slope_se, slope + critical * slope_se),
            intercept_confidence_interval=(intercept - critical * intercept_se,
                                           intercept + critical * intercept_se),
            r_squared=r_squared,
            residual_rms=math.sqrt(sum(value * value for value in residuals) / len(residuals)),
            max_abs_standardized_residual=max(standardized),
            chi_square=chi_square,
            reduced_chi_square=chi_square / dof,
            sample_count=len(xs),
            degrees_of_freedom=dof,
            confidence_level=confidence,
            weighting=weighting,
        )

    def compare_constant_and_linear(self, x_values, y_values, sigma_y=None):
        """Select constant versus linear trend with small-sample corrected AIC.

        With known standard deviations, the Gaussian chi-square likelihood is
        used. Otherwise residual variance is estimated from each candidate.
        At least five observations are required for finite AICc in both cases.
        """
        xs = tuple(_finite(value, "x value") for value in x_values)
        ys = tuple(_finite(value, "y value") for value in y_values)
        if len(xs) != len(ys):
            raise ValueError("x_values and y_values must have equal lengths")
        if len(xs) < 5:
            raise ValueError("at least five observations are required for AICc model selection")
        if sigma_y is None:
            weights = [1.0] * len(xs)
            weighting = "unweighted"
        else:
            sigmas = tuple(_finite(value, "sigma_y") for value in sigma_y)
            if len(sigmas) != len(xs):
                raise ValueError("sigma_y must match the observation count")
            if any(value <= 0.0 for value in sigmas):
                raise ValueError("sigma_y values must be positive")
            sigma_y = sigmas
            weights = [1.0 / (value * value) for value in sigmas]
            weighting = "known_standard_deviation"
        linear = self.fit_weighted_linear(xs, ys, sigma_y=sigma_y)
        mean = sum(weight * value for weight, value in zip(weights, ys)) / sum(weights)
        constant_chi_square = sum(
            weight * (value - mean) ** 2 for weight, value in zip(weights, ys)
        )
        linear_chi_square = linear.chi_square
        if sigma_y is None:
            def aicc(score, parameters):
                safe_score = max(score, 1.0e-300)
                k = parameters + 1  # mean/trend parameters plus estimated variance
                return (len(xs) * math.log(safe_score / len(xs))
                        + 2.0 * k + 2.0 * k * (k + 1) / (len(xs) - k - 1))
        else:
            def aicc(score, parameters):
                k = parameters
                return score + 2.0 * k + 2.0 * k * (k + 1) / (len(xs) - k - 1)
        constant_score = aicc(constant_chi_square, 1)
        linear_score = aicc(linear_chi_square, 2)
        selected = "linear" if linear_score < constant_score else "constant"
        return LinearModelSelection(
            selected_model=selected,
            constant_aicc=constant_score,
            linear_aicc=linear_score,
            delta_aicc=abs(linear_score - constant_score),
            weighting=weighting,
            sample_count=len(xs),
        )

    def fit_exponential_decay(self, samples, signal_uncertainties=None,
                              confidence_level=0.95):
        observations = tuple(samples)
        if len(observations) < 3:
            raise ValueError("at least three decay samples are required")
        if any(not isinstance(item, DecaySample) for item in observations):
            raise TypeError("samples must contain DecaySample records")
        log_uncertainties = None
        if signal_uncertainties is not None:
            signal_uncertainties = tuple(
                _finite(value, "signal uncertainty") for value in signal_uncertainties
            )
            if len(signal_uncertainties) != len(observations):
                raise ValueError("signal_uncertainties must match the sample count")
            if any(value <= 0 for value in signal_uncertainties):
                raise ValueError("signal uncertainties must be positive")
            log_uncertainties = tuple(
                uncertainty / sample.signal
                for uncertainty, sample in zip(signal_uncertainties, observations)
            )
        linear = self.fit_weighted_linear(
            [item.time_us for item in observations],
            [math.log(item.signal) for item in observations],
            sigma_y=log_uncertainties,
            confidence_level=confidence_level,
        )
        if linear.slope >= 0.0:
            raise ValueError("signal does not show a decaying exponential trend")
        tau = -1.0 / linear.slope
        tau_se = linear.slope_standard_error / (linear.slope * linear.slope)
        slope_low, slope_high = linear.slope_confidence_interval
        tau_low = -1.0 / slope_low if slope_low < 0.0 else None
        tau_high = -1.0 / slope_high if slope_high < 0.0 else None
        return ExponentialDecayStatisticalFit(
            time_constant_us=tau,
            amplitude=math.exp(linear.intercept),
            intercept=linear.intercept,
            slope=linear.slope,
            time_constant_standard_error_us=tau_se,
            time_constant_confidence_interval_us=(tau_low, tau_high),
            r_squared=linear.r_squared,
            residual_rms=linear.residual_rms,
            max_abs_standardized_residual=linear.max_abs_standardized_residual,
            chi_square=linear.chi_square,
            reduced_chi_square=linear.reduced_chi_square,
            sample_count=linear.sample_count,
            degrees_of_freedom=linear.degrees_of_freedom,
            confidence_level=linear.confidence_level,
            weighting=linear.weighting,
        )
