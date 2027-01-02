import pickle
import subprocess
import yaml

DEBUG = True


def load(body):
    return pickle.loads(body)


def conf(text):
    return yaml.load(text)


def run(name):
    subprocess.run("ls " + name, shell=True)
