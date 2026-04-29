# Elastic AWS IaaS Image Classifier

## Overview
A highly available, multi-tier cloud application designed to process concurrent deep-learning image classification requests. This project demonstrates Infrastructure as a Service (IaaS) principles by utilizing a completely decoupled architecture, allowing the web tier and application tier to scale independently based on real-time traffic demand.

## Architecture & Features
* **Decoupled Multi-Tier System:** Utilized Amazon SQS to separate the Web Tier (controller) from the Application Tier (inference workers), ensuring no dropped requests during traffic spikes.
* **Custom Autoscaling Engine:** Engineered a dynamic autoscaling controller that monitors SQS queue depth and automatically provisions or terminates up to 15 EC2 instances on demand, scaling back to zero when idle to optimize compute costs.
* **Warm Cache Optimization:** Implemented a DynamoDB caching layer to store and retrieve previously computed inference results. This bypassed redundant PyTorch executions, reducing average request latency from 0.4s to under 0.1s during warm-cache workloads.
* **Object Persistence:** Managed raw image data ingest and storage using Amazon S3, passing only lightweight references through the SQS message broker to maintain high throughput.

## System Flow
1.  **Ingest:** The Web Tier receives concurrent HTTP POST requests containing images, saves the files to S3, and pushes a task message to the Request SQS Queue.
2.  **Scale:** The custom autoscaler detects the queue depth and boots EC2 application workers.
3.  **Process:** Workers pull tasks from SQS. They first check DynamoDB for a cached result. If none exists, they download the image from S3, run the PyTorch inference, and save the result to DynamoDB.
4.  **Respond:** Workers push the result to the Response SQS Queue, which the Web Tier consumes to respond to the original HTTP request.


### System Architecture

```mermaid
graph TD
    %% Define external users
    User((Users))

    %% Define the Web Tier
    subgraph "Web Tier (EC2)"
        Controller[Controller / server.py]
    end

    %% Define the Message Queues
    subgraph "Amazon SQS"
        ReqQueue[Request Queue]
        RespQueue[Response Queue]
    end

    %% Define the App Tier
    subgraph "Application Tier (Auto-Scaled EC2s)"
        Worker1[Worker Node]
        Worker2[Worker Node]
        WorkerN[Worker Node...]
    end

    %% Define Storage
    subgraph "AWS Storage"
        S3[(S3 Input Bucket)]
        DB[(DynamoDB Cache)]
    end

    %% Draw Connections
    User -- "HTTP POST (Image)" --> Controller
    Controller -- "Return Result" --> User
    
    Controller -- "1. Upload Image" --> S3
    Controller -- "2. Send Task" --> ReqQueue
    
    ReqQueue -- "3. Pull Task" --> Worker1
    ReqQueue -.-> Worker2
    ReqQueue -.-> WorkerN
    
    Worker1 -- "4. Fetch Image" --> S3
    Worker1 -- "5. Save Result" --> DB
    Worker1 -- "6. Push Result" --> RespQueue
    
    RespQueue -- "7. Poll for Result" --> Controller
```
