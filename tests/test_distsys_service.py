"""Model service replicas and the load balancer in front of them, run as in-process HTTP servers on free ports."""
import json
import threading
import urllib.error
import urllib.request

import numpy as np
import pytest
import torch
from http.server import ThreadingHTTPServer

from distsys import loadbalancer, modelservice
from explain.ism_importance import brute_force_importance
from explain.tiny_cnn import centre_crop, one_hot
from distsys_helpers import make_random_study_model

BASES = "ACGT"


def random_sequence(seed):
    indices = np.random.default_rng(seed).integers(0, 4, size=601)
    return "".join(BASES[i] for i in indices), indices


@pytest.fixture
def model_paths(tmp_path):
    paths = {}
    for recipe, seed in (("C", 1), ("D", 2)):
        path = tmp_path / f"{recipe}.pt"
        torch.save(make_random_study_model(seed).state_dict(), path)
        paths[recipe] = path
    return paths


def start_server(handler_class):
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler_class)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def start_replica(name, model_paths):
    service = modelservice.ModelService(name, model_paths["C"], model_paths["D"])
    handler = type(f"Handler_{name}", (modelservice.Handler,), {"service": service})
    return start_server(handler)


def start_load_balancer(replica_urls):
    replicas = [loadbalancer.Replica(f"r{i}", url) for i, url in enumerate(replica_urls)]
    balancer = loadbalancer.LoadBalancer(replicas)
    handler = type("Handler_lb", (loadbalancer.Handler,), {"lb": balancer})
    server, url = start_server(handler)
    return server, url, balancer


def post_score(url, sequence):
    request = urllib.request.Request(url + "/score", data=json.dumps({"sequence": sequence}).encode(),
                                     method="POST", headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.status, json.loads(response.read())


def get_json(url):
    with urllib.request.urlopen(url, timeout=10) as response:
        return json.loads(response.read())


def stop(server):
    server.shutdown()
    server.server_close()


def test_score_is_the_model_logit_and_ism_matches_the_reference(model_paths):
    service = modelservice.ModelService("r1", model_paths["C"], model_paths["D"])
    sequence, indices = random_sequence(7)
    answer = service.score(sequence)
    with torch.no_grad():
        logit_c = float(service.model_c(one_hot(centre_crop(indices[None, :]))).squeeze())
    assert answer["recipe_c"]["score"] == pytest.approx(logit_c, abs=1e-5)
    np.testing.assert_allclose(answer["recipe_d"]["ism"], brute_force_importance(service.model_d, indices), rtol=1e-4, atol=1e-6)


def test_a_sequence_of_the_wrong_length_gets_a_400(model_paths):
    server, url = start_replica("r1", model_paths)
    try:
        with pytest.raises(urllib.error.HTTPError) as error:
            post_score(url, "ACGT")
        assert error.value.code == 400
    finally:
        stop(server)


def test_requests_keep_being_answered_after_one_replica_is_killed(model_paths):
    first, first_url = start_replica("r1", model_paths)
    second, second_url = start_replica("r2", model_paths)
    lb_server, lb_url, _ = start_load_balancer([first_url, second_url])
    sequence, _ = random_sequence(8)
    try:
        status, before = post_score(lb_url, sequence)
        assert status == 200
        stop(first)
        answers = [post_score(lb_url, sequence) for _ in range(4)]
        assert all(status == 200 for status, _ in answers)
        assert all(answer["replica"] == "r2" for _, answer in answers)
        assert all(answer["recipe_c"] == before["recipe_c"] and answer["recipe_d"] == before["recipe_d"]
                   for _, answer in answers)  # the surviving replica gives the same scores
    finally:
        stop(second)
        stop(lb_server)


def test_the_load_balancer_health_page_reports_live_replicas_as_ok(model_paths):
    replica, replica_url = start_replica("r1", model_paths)
    lb_server, lb_url, _ = start_load_balancer([replica_url])
    try:
        page = get_json(lb_url + "/health")
        assert page["replicas"]["r0"]["ok"] is True
    finally:
        stop(replica)
        stop(lb_server)


def test_the_client_moves_to_the_second_load_balancer_when_the_first_is_killed(model_paths):
    from distsys.client import FailoverClient

    replica, replica_url = start_replica("r1", model_paths)
    first_lb, first_url, _ = start_load_balancer([replica_url])
    second_lb, second_url, _ = start_load_balancer([replica_url])
    client = FailoverClient([first_url, second_url])
    sequence, _ = random_sequence(9)
    try:
        status, before, answered_by = client.score(sequence)
        assert status == 200 and answered_by == first_url
        stop(first_lb)
        status, after, answered_by = client.score(sequence)
        assert status == 200 and answered_by == second_url
        assert after["recipe_c"] == before["recipe_c"]
        assert client.score("ACGT")[0] == 400  # a bad request is answered, not retried elsewhere
    finally:
        stop(replica)
        stop(second_lb)
