import time
def test_a():
    time.sleep(0.5)
    "time.sleep(40)"  # time.sleep(41)
    # test-cost: allow proves a negative
    time.sleep(5)
    time.sleep(1)  # test-cost: allow poll
