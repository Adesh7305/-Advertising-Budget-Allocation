
from allocation import objective_score


# Test cost per outcome
metrics_cpa = {
    "cost_per_outcome": 6
}

print("COST PER OUTCOME:")
print(objective_score(
    metrics_cpa,
    "cost_per_outcome",
    {}
))


# Test maximum confirmed outcomes
metrics_outcomes = {
    "primary_outcomes": 15
}

print("\nMAX CONFIRMED OUTCOMES:")
print(objective_score(
    metrics_outcomes,
    "max_confirmed_outcomes",
    {}
))


# Test net value
metrics_net = {
    "primary_outcomes": 15,
    "spend_usd": 61
}

request_net = {
    "outcome_value_usd": 26,
    "incentive_cost_usd": None
}

print("\nNET VALUE:")
print(objective_score(
    metrics_net,
    "net_value",
    request_net
))
