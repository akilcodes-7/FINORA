"""Run dataset audit/preprocessing and all categorizer baselines end-to-end."""
from ml.data.prepare_dataset import prepare
from ml.training.train_categorizer import train

if __name__=="__main__":
    prepare()
    train()
