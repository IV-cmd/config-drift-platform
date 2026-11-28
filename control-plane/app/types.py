from typing import Literal

type Source = Literal["k8s", "ansible"]
type RunStatus = Literal["ok", "partial", "failed"]
