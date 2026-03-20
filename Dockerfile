# Use an official, lightweight Python 3.10 image
FROM python:3.10-slim

# Tell Python not to buffer the terminal output so we can see logs instantly
ENV PYTHONUNBUFFERED=1

# Create and navigate to a working directory inside the container
WORKDIR /app

# Install system-level dependencies (required for some AI/Math libraries)
RUN apt-get update && apt-get install -y build-essential && rm -rf /var/lib/apt/lists/*

# Copy your requirements and install them
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy all your project files into the container
COPY . .