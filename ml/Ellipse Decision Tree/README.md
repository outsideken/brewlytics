# Ellipse Decision Tree (2022)

A scikit-learn `DecisionTreeClassifier` that tags synthetic ellipses with one
of six classes. Four Python Script stages, in this order:

| Step | Script | In | Out |
|---|---|---|---|
| 1 | [plot_classes.py](plot_classes.py) | `inputs.table`: the user-defined ellipse classes (CSV) | `outputs.resource`: a PNG of the class curves |
| 2 | [make_dataset.py](make_dataset.py) | `inputs.string`: configuration (JSON); `inputs.table`: the classes | `outputs.table`: a tagged train/test dataset of random ellipses |
| 3 | [train_tree.py](train_tree.py) | `inputs.string`: configuration; `inputs.tables[0]`: the tagged dataset | `outputs.tables`, `outputs.resource` (the tree as a PNG), `outputs.string` (a summary report) |
| 4 | [classify.py](classify.py) | `inputs.resource`: a trained classifier (pickle); `inputs.tables[0]`: ellipses to tag | `outputs.table`: the ellipses with their class |

Step 1 only shows the classes; the dataset doesn't depend on it.

**Note.** `classify.py` reads a pickled classifier, but this copy of
`train_tree.py` writes the tree as a PNG, not a pickle. The pickle came from a
version of the model in brew that isn't in this repo.

Model on the brew demo site:
[Classify Ellipse Dataset Using a Trained 6-Class DecisionTreeClassifier](https://demo.brewlytics.com/app/#/build/cb916f8a-b83a-44b4-cbbc-499a3a3b6a27).

These scripts predate the current workflow layout (no `run_local.py` or tests)
and use the older `inputs.string` configuration.
