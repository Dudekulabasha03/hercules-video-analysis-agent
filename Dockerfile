# Hercules Video Deviation Analysis Agent
# Multi-stage build for optimized image size

FROM python:3.11-slim as builder

# Set working directory
WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# Production stage
FROM python:3.11-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

# Install runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-eng \
    libgl1-mesa-glx \
    libglib2.0-0 \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN useradd --create-home --shell /bin/bash agent
USER agent

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /root/.local /home/agent/.local
ENV PATH=/home/agent/.local/bin:$PATH

# Copy application code
COPY --chown=agent:agent app/ ./app/
COPY --chown=agent:agent sample_inputs/ ./sample_inputs/

# Create output directories
RUN mkdir -p outputs/evidence

# Set default command
ENTRYPOINT ["python", "-m", "app.main"]

# Default arguments (can be overridden)
CMD ["--help"]

# Labels
LABEL maintainer="analysis-agent@example.com" \
      version="1.0.0" \
      description="Hercules Video Deviation Analysis Agent"
