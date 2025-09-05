# --- STAGE 1: The "Builder" stage ---
# We name this stage "builder" so we can refer to it later.
FROM python:3.10-slim AS builder

WORKDIR /builder
COPY requirements.txt .

# In this stage, we USE the internet to download and install packages
# into a temporary folder named /install.
# Pip will automatically fetch the correct Linux-compatible versions.
RUN pip install --no-cache-dir --prefix="/install" -r requirements.txt

# --- STAGE 2: The "Final" application stage ---
# This starts a fresh, clean image. Nothing from the "builder" stage
# is included by default, which keeps our final image small.
FROM python:3.10-slim

# Set the final working directory
WORKDIR /app

# Set environment variables for Python
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
 
COPY --from=builder /install /usr/local

# Copy the custom corporate CA certificate into a standard location within the image.
# We will reference this path in our Python code.
COPY fortebank_full_chain.pem /etc/ssl/certs/fortebank_full_chain.pem

COPY hh_api_integration_v2.py .
COPY app_mvp_v2.py .

EXPOSE 8501

CMD ["streamlit", "run", "app_mvp_v2.py", "--server.port=8501", "--server.address=0.0.0.0"]