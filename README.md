# [brewlytics](https://brewlytics.com)

brewlytics is a browser-based data analytics platform that allows analysts to solve and automate their organization’s most challenging data problems. Without writing a line of code, brewlytics functional blocks empower analysts to intuitively capture their data processing workflows and expose their results through custom Web-based dashboards to decision makers. 

Using Python in brewlytics allows users to leverage the power of Python and its libraries to bring new functionality to their workflows.

This repository contains Python script examples for brewlytics. The d3.js workflows are for the **Python Script** functional. Older scripts are for *Define Python Script*. 

The use of Github with brewlytics allows users to do the following:

* Version control and tracking for code changes
* Aid in discovery of Python-based solutions already implemented in brewlytics without having to dig through models

This repository is a work in progress.

**Live examples:** [outsideken.github.io/brewlytics](https://outsideken.github.io/brewlytics/). Open the interactive pages in your browser, no install needed.

<hr>

* Visualizations
    * [Rockwell](models/Rockwell/): a place and satellites → a sky plot and map of their passes. Example: a Russian constellation over Washington. [Live](https://outsideken.github.io/brewlytics/rockwell/rassvet-over-washington.html).
    * [d3.js workflows](models/d3js/README.md), the index of the four current lessons
        * [Force-Directed Network Graph](models/d3js/Force-Directed%20Network%20Graph/): nodes and edges → interactive page. Six examples: The Simpsons, Les Misérables, Florentine families, Henry VIII, Star Trek, the Solar System. [The Simpsons is live](https://outsideken.github.io/brewlytics/network-graph/the-simpsons.html).
        * [Timeline](models/d3js/Timeline/): events → a zoomable timeline. Example: Solar System discoveries.
        * [Bubble Map](models/d3js/Bubble%20Map/): located points → a bubble map. Example: USGS earthquakes. [Live](https://outsideken.github.io/brewlytics/bubble-map/usgs-earthquakes.html).
        * [Orthographic Globe](models/d3js/Orthographic%20Globe/): lines → a globe you can turn. Four examples: submarine cables (2018), tropical cyclones (2025), white storks (1991–2017), east Australian humpback whales (2008–2011). [The cables are live](https://outsideken.github.io/brewlytics/orthographic-globe/submarine-cables-2018.html).
    
* Python Models
    * [Python models](python-models/): small single-job models, each a folder named as in brew
        * [Temporal Range](python-models/Temporal%20Range/): `today`, a date, a span or a duration → `start|end` in UTC

* brewlytics Machine Learning
    * [Classify Ellipse Dataset Using a Trained 6-Class DecisionTreeClassifier](https://demo.brewlytics.com/app/#/build/cb916f8a-b83a-44b4-cbbc-499a3a3b6a27)
        * [The four scripts, in order](ml/Ellipse%20Decision%20Tree/): plot the classes, make the tagged dataset, train the tree, apply it

* brewlytics Sub-Models & Utilities
    * [Persist Resource with Auto-MIME Typing v2.0](submodels/Auto-MIME%20Type/)
    * [Save Resource with Email Notification](submodels/Save%20Resource%20with%20Email%20Notification/) — [model on demo](https://demo.brewlytics.com/app/#/build/858214aa-0574-48e1-be8a-666efe8445b5)
    * [brewlytics Notifications](submodels/brewlytics%20Notifications/)
        
<hr>

<p><center>Questions or ideas about this repository: <a href="https://github.com/outsideken/brewlytics/issues">open an issue on GitHub</a>.</center></p>



