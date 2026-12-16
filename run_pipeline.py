"""Root entry point for the Deutsche Bahn Rail & Weather Polyglot Pipeline.

Run locally:
    python run_pipeline.py

Run with Amazon S3 + MongoDB Atlas (after configuring `.env`):
    python run_pipeline.py --storage s3 --mongo atlas
"""

from src.pipeline.run_all import main

if __name__ == "__main__":
    main()
