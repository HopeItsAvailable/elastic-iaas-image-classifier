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
graph LR
    %% Actors and Storage
    User((Users))
    S3[(Input Bucket)]
    DB[(DynamoDB<br/>Warm Cache & Results)]

    %% Web Tier
    subgraph "Web Tier"
        Controller[Controller]
    end

    %% SQS Queues
    subgraph "Amazon SQS"
        ReqQueue[Request Queue]
        RespQueue[Response Queue]
    end

    %% App Tier
    subgraph "Application Tier"
        AppNodes[Worker Instances]
    end

    %% Web Tier Connections
    User -- "Images" --> Controller
    Controller -- "Results" --> User
    Controller -- "Images" --> S3
    Controller -- "Requests" --> ReqQueue
    RespQueue -- "Results" --> Controller

    %% App Tier Connections
    ReqQueue -- "Requests" --> AppNodes
    AppNodes <--> |"Cache Lookup / Write"| DB
    S3 -- "Images (Cache Miss)" --> AppNodes
    AppNodes -- "Results" --> RespQueue

    %% Autoscaling Link
    Controller -. "Autoscaling" .-> AppNodes
```
