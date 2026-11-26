from app.services.collection import Observation
from app.services.kubernetes import deployment_facts


def test_normalize_deployment() -> None:
    raw = {
        "metadata": {"name": "nginx", "namespace": "web", "labels": {"app": "nginx"}},
        "spec": {
            "replicas": 2,
            "template": {
                "spec": {
                    "containers": [
                        {"name": "nginx", "image": "nginx:1.27"},
                        {"name": "proxy", "image": "envoy:v1.33"},
                    ]
                }
            },
        },
    }
    assert deployment_facts(raw) == [
        Observation("deployment/web/nginx", "replicas", 2),
        Observation("deployment/web/nginx", "labels", {"app": "nginx"}),
        Observation("deployment/web/nginx", "container.nginx.image", "nginx:1.27"),
        Observation("deployment/web/nginx", "container.proxy.image", "envoy:v1.33"),
    ]
