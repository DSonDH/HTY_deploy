import numpy as np
import scipy.sparse as sp

from sklearn.base import is_classifier, BaseEstimator, clone
from sklearn.utils import Bunch, _print_elapsed_time, check_random_state
from sklearn.utils.validation import (
    _check_fit_params,
    check_is_fitted,
    has_fit_parameter,
)
from sklearn.utils.parallel import delayed, Parallel
from sklearn.utils.multiclass import check_classification_targets
from sklearn.utils.metadata_routing import (
    _routing_enabled,
    process_routing,
)
from sklearn.utils._param_validation import HasMethods, StrOptions
from sklearn.model_selection import cross_val_predict
from sklearn.multioutput import (
    _fit_estimator,
    MultiOutputRegressor,
    MultiOutputClassifier,
)


class MyMultiOutputClassifier(MultiOutputClassifier):
    def __init__(self) -> None:
        assert False, "Write your elegant code here !"


class MyMultiOutputRegressor(MultiOutputRegressor):
    """modified with the following stack overflow answer
    https://stackoverflow.com/questions/66785587/how-do-i-use-validation-sets-on-multioutputregressor-for-xgbregressor
    some code lines are modified more.
    """

    def fit(self, X: np.ndarray, y: np.ndarray, sample_weight=None, **fit_params):
        """Fit the model to data.
        Fit a separate model for each output variable.
        Parameters
        ----------
        X : {array-like, sparse matrix} of shape (n_samples, n_features)
            Data.
        y : {array-like, sparse matrix} of shape (n_samples, n_outputs)
            Multi-output targets. An indicator matrix turns on multilabel
            estimation.
        sample_weight : array-like of shape (n_samples,), default=None
            Sample weights. If None, then samples are equally weighted.
            Only supported if the underlying regressor supports sample
            weights.
        **fit_params : dict of string -> object
            Parameters passed to the ``estimator.fit`` method of each step.
            .. versionadded:: 0.23
        Returns
        -------
        self : object
        """

        if not hasattr(self.estimator, "fit"):
            raise ValueError("The base estimator should implement a fit method")

        X, y = self._validate_data(
            X, y, force_all_finite=False, multi_output=True, accept_sparse=True
        )

        if is_classifier(self):
            check_classification_targets(y)

        if y.ndim == 1:
            raise ValueError(
                "y must have at least two dimensions for "
                "multi-output regression but has only one."
            )

        if sample_weight is not None and not has_fit_parameter(
            self.estimator, "sample_weight"
        ):
            raise ValueError("Underlying estimator does not support sample weights.")

        fit_params_validated = _check_fit_params(X, fit_params)
        X_val, Y_val = fit_params_validated.pop("eval_set")[0]

        self.estimators_ = Parallel(n_jobs=self.n_jobs)(
            delayed(_fit_estimator)(
                self.estimator,
                X,
                y[:, i],
                sample_weight,
                **fit_params_validated,
                eval_set=[(X_val, Y_val[:, i])],
            )
            for i in range(y.shape[1])
        )
        return self

        # 실제로 개별 모델의 메모리 주소가 다른지 직접 확인 함 : 진짜 개별모델임 !
        # for i in range(y.shape[1]):
        #     test2 = self.estimators_[i]
        #     # print(test2[1][0].__str__())
        #     print(hex(id(test2)))


class MyIterativeML(BaseEstimator):
    """TODO: Tree 기반 모델의 학습 방법상, fit 여러번 call 하는게 의미가 없다면
    이 클래스 없애기 !!!"""

    _parameter_constraints: dict = {
        "base_estimator": [HasMethods(["fit", "predict"])],
        "order": ["array-like", StrOptions({"random"}), None],
        "cv": ["cv_object", StrOptions({"prefit"})],
        "random_state": ["random_state"],
        "verbose": ["boolean"],
    }

    def __init__(self, base_estimator, *, order=None, random_state=None, verbose=False):
        self.model_name = base_estimator.__str__()[:3]
        self.base_estimator = base_estimator
        self.order = order
        # self.cv = cv
        self.random_state = random_state
        self.verbose = verbose
        self.pred_len = None

    def _log_message(self, *, estimator_idx, n_estimators, processing_msg):
        if not self.verbose:
            return None
        return f"({estimator_idx} of {n_estimators}) {processing_msg}"

    def fit(self, X: np.ndarray, Y: np.ndarray, **fit_params):
        """Fit the model to data matrix X and targets Y.

        Parameters
        ----------
        X : {array-like, sparse matrix} of shape (n_samples, n_features)
            The input data.

        Y : array-like of shape (n_samples, n_classes)
            The target values.

        **fit_params : dict of string -> object
            Parameters passed to the `fit` method of each step.

            .. versionadded:: 0.23

        Returns
        -------
        self : object
            Returns a fitted instance.
        """
        X, Y = self._validate_data(X, Y, multi_output=True, accept_sparse=True)

        assert (
            Y.shape[1] == X.shape[1] - 1
        ), "X seems to have too much feature for this iterative(chain) head style"

        # set prediction length
        self.pred_len = Y.shape[1]

        random_state = check_random_state(self.random_state)
        self.order_ = self.order
        if isinstance(self.order_, tuple):
            self.order_ = np.array(self.order_)

        if self.order_ is None:
            self.order_ = np.array(range(self.pred_len))
        elif isinstance(self.order_, str):
            if self.order_ == "random":
                self.order_ = random_state.permutation(self.pred_len)
        elif sorted(self.order_) != list(range(self.pred_len)):
            raise ValueError("invalid order")

        Y_pred_chain = Y[:, self.order_]
        if sp.issparse(X):
            X_aug = sp.hstack((X, Y_pred_chain), format="lil")
            X_aug = X_aug.tocsr()
        else:
            X_aug = np.hstack((X, Y_pred_chain))

        del Y_pred_chain

        if _routing_enabled():
            routed_params = process_routing(
                obj=self, method="fit", other_params=fit_params
            )
        else:
            routed_params = Bunch(estimator=Bunch(fit=fit_params))

        X_val, Y_val = routed_params.estimator.fit.pop("eval_set")[0]
        Y_val_pred_chain = Y_val[:, self.order_]

        if sp.issparse(X_val):
            X_val_aug = sp.hstack((X_val, Y_val_pred_chain), format="lil")
            X_val_aug = X_val_aug.tocsr()
        else:
            X_val_aug = np.hstack((X_val, Y_val_pred_chain))

        for chain_idx in range(self.pred_len):
            x = X_aug[:, chain_idx : (X.shape[1] + chain_idx)]
            y = Y[:, self.order_[chain_idx]]

            x_val = X_val_aug[:, chain_idx : (X_val.shape[1] + chain_idx)]
            y_val = Y_val[:, self.order_[chain_idx]]

            # X에 여러 feature 들어가게 하려면, feature reshape해서
            # 여러 output 생기게 코드를 짜야함.

            # FIXME: 그리고 시계열 아닌 메타정보 추가하고프면, 시계열 인덱싱,
            # FIXME: reshape 이후에 따로 추가해야함. 이는 for loop 안에서 이뤄져야
            # 할거같은데 ?
            if self.model_name == "LGB":
                self.base_estimator.fit(
                    x,
                    y,
                    init_model=self.base_estimator if chain_idx > 0 else None,
                    **routed_params.estimator.fit,
                    eval_set=[(x_val, y_val)],
                )
            elif self.model_name == "XGB":
                self.base_estimator.fit(
                    x,
                    y,
                    xgb_model=self.base_estimator if chain_idx > 0 else None,
                    **routed_params.estimator.fit,
                    eval_set=[(x_val, y_val)],
                )
            else:
                raise ValueError("model name is strange. check utils_ml.py!")

        return self

    def predict(self, X: np.ndarray):
        """Predict on the data matrix X using the ClassifierChain model.

        Parameters
        ----------
        X : {array-like, sparse matrix} of shape (n_samples, n_features)
            The input data.

        Returns
        -------
        Y_pred : array-like of shape (n_samples, n_classes)
            The predicted values.
        """

        check_is_fitted(self)
        X = self._validate_data(X, accept_sparse=True, reset=False)
        Y_pred_chain = np.zeros((X.shape[0], self.pred_len))
        for chain_idx in range(self.pred_len):
            previous_predictions = Y_pred_chain[:, :chain_idx]
            if sp.issparse(X):
                if chain_idx == 0:
                    X_aug = X
                else:
                    X_aug = sp.hstack((X, previous_predictions))
            else:
                X_aug = np.hstack((X, previous_predictions))
            Y_pred_chain[:, chain_idx] = self.base_estimator.predict(
                X_aug[:, chain_idx : (X.shape[1] + chain_idx)]
            )

        inv_order = np.empty_like(self.order_)
        inv_order[self.order_] = np.arange(len(self.order_))
        Y_pred = Y_pred_chain[:, inv_order]

        return Y_pred


class MyRegressorChain(BaseEstimator):
    _parameter_constraints: dict = {
        "base_estimator": [HasMethods(["fit", "predict"])],
        "order": ["array-like", StrOptions({"random"}), None],
        "cv": ["cv_object", StrOptions({"prefit"})],
        "random_state": ["random_state"],
        "verbose": ["boolean"],
    }

    def __init__(
        self, base_estimator, *, order=None, cv=None, random_state=None, verbose=False
    ):
        self.model_name = base_estimator.__str__()[:3]
        self.base_estimator = base_estimator
        self.order = order
        self.cv = cv
        self.random_state = random_state
        self.verbose = verbose
        self.pred_len = None

    def _log_message(self, *, estimator_idx, n_estimators, processing_msg):
        if not self.verbose:
            return None
        return f"({estimator_idx} of {n_estimators}) {processing_msg}"

    def fit(self, X: np.ndarray, Y: np.ndarray, **fit_params):
        """Fit the model to data matrix X and targets Y.
        #TODO: meta 정보 추가해서 매 iteration마다 추가되도록. val에도 동일하게 적용되게.

        Parameters
        ----------
        X : {array-like, sparse matrix} of shape (n_samples, n_features)
            The input data.

        Y : array-like of shape (n_samples, n_classes)
            The target values.

        **fit_params : dict of string -> object
            Parameters passed to the `fit` method of each step.

            .. versionadded:: 0.23

        Returns
        -------
        self : object
            Returns a fitted instance.
        """
        X, Y = self._validate_data(X, Y, multi_output=True, accept_sparse=True)

        assert (
            Y.shape[1] == X.shape[1] - 1
        ), "X seems to have too much feature for this iterative(chain) head style"

        # set prediction length
        self.pred_len = Y.shape[1]

        random_state = check_random_state(self.random_state)
        self.order_ = self.order
        if isinstance(self.order_, tuple):
            self.order_ = np.array(self.order_)

        if self.order_ is None:
            self.order_ = np.array(range(self.pred_len))
        elif isinstance(self.order_, str):
            if self.order_ == "random":
                self.order_ = random_state.permutation(self.pred_len)
        elif sorted(self.order_) != list(range(self.pred_len)):
            raise ValueError("invalid order")

        self.estimators_ = [clone(self.base_estimator) for _ in range(self.pred_len)]

        if self.cv is None:
            Y_pred_chain = Y[:, self.order_]
            if sp.issparse(X):
                X_aug = sp.hstack((X, Y_pred_chain), format="lil")
                X_aug = X_aug.tocsr()
            else:
                X_aug = np.hstack((X, Y_pred_chain))

        elif sp.issparse(X):
            Y_pred_chain = sp.lil_matrix((X.shape[0], self.pred_len))
            X_aug = sp.hstack((X, Y_pred_chain), format="lil")

        else:
            Y_pred_chain = np.zeros((X.shape[0], self.pred_len))
            X_aug = np.hstack((X, Y_pred_chain))

        del Y_pred_chain

        if _routing_enabled():
            routed_params = process_routing(
                obj=self, method="fit", other_params=fit_params
            )
        else:
            routed_params = Bunch(estimator=Bunch(fit=fit_params))

        X_val, Y_val = routed_params.estimator.fit.pop("eval_set")[0]
        Y_val_pred_chain = Y_val[:, self.order_]

        if sp.issparse(X_val):
            X_val_aug = sp.hstack((X_val, Y_val_pred_chain), format="lil")
            X_val_aug = X_val_aug.tocsr()
        else:
            X_val_aug = np.hstack((X_val, Y_val_pred_chain))

        for chain_idx, estimator in enumerate(self.estimators_):
            message = self._log_message(
                estimator_idx=chain_idx + 1,
                n_estimators=len(self.estimators_),
                processing_msg=f"Processing order {self.order_[chain_idx]}",
            )
            y = Y[:, self.order_[chain_idx]]

            x_val = X_val_aug[:, : (X_val.shape[1] + chain_idx)]
            y_val = Y_val[:, self.order_[chain_idx]]

            with _print_elapsed_time("Chain", message):
                estimator.fit(
                    X_aug[:, : (X.shape[1] + chain_idx)],
                    y,
                    **routed_params.estimator.fit,
                    eval_set=[(x_val, y_val)],
                )

            if self.cv is not None and chain_idx < len(self.estimators_) - 1:
                col_idx = X.shape[1] + chain_idx
                cv_result = cross_val_predict(
                    self.base_estimator, X_aug[:, :col_idx], y=y, cv=self.cv
                )
                if sp.issparse(X_aug):
                    X_aug[:, col_idx] = np.expand_dims(cv_result, 1)
                else:
                    X_aug[:, col_idx] = cv_result

        return self

    def predict(self, X: np.ndarray):
        """Predict on the data matrix X using the ClassifierChain model.

        Parameters
        ----------
        X : {array-like, sparse matrix} of shape (n_samples, n_features)
            The input data.

        Returns
        -------
        Y_pred : array-like of shape (n_samples, n_classes)
            The predicted values.
        """
        check_is_fitted(self)
        X = self._validate_data(X, accept_sparse=True, reset=False)
        Y_pred_chain = np.zeros((X.shape[0], len(self.estimators_)))
        for chain_idx, estimator in enumerate(self.estimators_):
            previous_predictions = Y_pred_chain[:, :chain_idx]
            if sp.issparse(X):
                if chain_idx == 0:
                    X_aug = X
                else:
                    X_aug = sp.hstack((X, previous_predictions))
            else:
                X_aug = np.hstack((X, previous_predictions))
            Y_pred_chain[:, chain_idx] = estimator.predict(X_aug)

        inv_order = np.empty_like(self.order_)
        inv_order[self.order_] = np.arange(len(self.order_))
        Y_pred = Y_pred_chain[:, inv_order]

        return Y_pred


class MyClassifierChain(BaseEstimator):
    """Write your elegent code here !"""

    def __init__(self):
        assert False, "Write your elegant code here !"

    # @_available_if_base_estimator_has("predict_proba")
    # def predict_proba(self, X):
    #     """Predict probability estimates.

    #     Parameters
    #     ----------
    #     X : {array-like, sparse matrix} of shape (n_samples, n_features)
    #         The input data.

    #     Returns
    #     -------
    #     Y_prob : array-like of shape (n_samples, n_classes)
    #         The predicted probabilities.
    #     """
    #     X = self._validate_data(X, accept_sparse=True, reset=False)
    #     Y_prob_chain = np.zeros((X.shape[0], len(self.estimators_)))
    #     Y_pred_chain = np.zeros((X.shape[0], len(self.estimators_)))
    #     for chain_idx, estimator in enumerate(self.estimators_):
    #         previous_predictions = Y_pred_chain[:, :chain_idx]
    #         if sp.issparse(X):
    #             X_aug = sp.hstack((X, previous_predictions))
    #         else:
    #             X_aug = np.hstack((X, previous_predictions))
    #         Y_prob_chain[:, chain_idx] = estimator.predict_proba(X_aug)[:, 1]
    #         Y_pred_chain[:, chain_idx] = estimator.predict(X_aug)
    #     inv_order = np.empty_like(self.order_)
    #     inv_order[self.order_] = np.arange(len(self.order_))
    #     Y_prob = Y_prob_chain[:, inv_order]

    #     return Y_prob

    # @_available_if_base_estimator_has("decision_function")
    # def decision_function(self, X):
    #     """Evaluate the decision_function of the models in the chain.

    #     Parameters
    #     ----------
    #     X : array-like of shape (n_samples, n_features)
    #         The input data.

    #     Returns
    #     -------
    #     Y_decision : array-like of shape (n_samples, n_classes)
    #         Returns the decision function of the sample for each model
    #         in the chain.
    #     """
    #     X = self._validate_data(X, accept_sparse=True, reset=False)
    #     Y_decision_chain = np.zeros((X.shape[0], len(self.estimators_)))
    #     Y_pred_chain = np.zeros((X.shape[0], len(self.estimators_)))
    #     for chain_idx, estimator in enumerate(self.estimators_):
    #         previous_predictions = Y_pred_chain[:, :chain_idx]
    #         if sp.issparse(X):
    #             X_aug = sp.hstack((X, previous_predictions))
    #         else:
    #             X_aug = np.hstack((X, previous_predictions))
    #         Y_decision_chain[:, chain_idx] = estimator.decision_function(X_aug)
    #         Y_pred_chain[:, chain_idx] = estimator.predict(X_aug)

    #     inv_order = np.empty_like(self.order_)
    #     inv_order[self.order_] = np.arange(len(self.order_))
    #     Y_decision = Y_decision_chain[:, inv_order]

    #     return Y_decision

    # def get_metadata_routing(self):
    #     """Get metadata routing of this object.

    #     Please check :ref:`User Guide <metadata_routing>` on how the routing
    #     mechanism works.

    #     .. versionadded:: 1.3

    #     Returns
    #     -------
    #     routing : MetadataRouter
    #         A :class:`~utils.metadata_routing.MetadataRouter` encapsulating
    #         routing information.
    #     """
    #     router = MetadataRouter(owner=self.__class__.__name__).add(
    #         estimator=self.base_estimator,
    #         method_mapping=MethodMapping().add(callee="fit", caller="fit"),
    #     )
    #     return router

    # def _more_tags(self):
    #     return {"_skip_test": True, "multioutput_only": True}
