# Use Python 3.10 slim image
FROM python:3.10-slim

# Set working directory
WORKDIR /app

# Install system dependencies for ffmpeg
RUN apt-get update && apt-get install -y \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Copy application code
COPY main.py ./

# Install dependencies
RUN pip install --no-cache-dir flask openai python-dotenv werkzeug

# Create necessary directories
RUN mkdir -p uploads transcripts output

# Expose Flask port
EXPOSE 5000

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV FLASK_APP=main.py

# Run Flask application
CMD ["python", "main.py"]
