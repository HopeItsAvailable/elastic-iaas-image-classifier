from fastapi import FastAPI, File, UploadFile
from fastapi.responses import PlainTextResponse
import pandas as pd
import uvicorn
import boto3  # for aws services
import os
import traceback
import csv
import json
from pathlib import Path


# global variables
ASU_ID = "1223683773"
S3_NAME = "1223683773-in-bucket"
DB_NAME = "1223683773-dynamoDB"

# setup s3 client and dynamodb client
s3 = boto3.client(
    "s3",
    region_name="us-west-2",
)

dynamodb = boto3.resource("dynamodb", region_name="us-west-2")
table = dynamodb.Table(DB_NAME)

sqsReq = boto3.client("sqs", region_name="us-west-2")
sqsRes = boto3.client("sqs", region_name="us-west-2")

sqsReqURL = sqsReq.get_queue_url(QueueName="1223683773-req-queue")
sqsResURL = sqsRes.get_queue_url(QueueName="1223683773-resp-queue")

app = FastAPI()


@app.post("/", response_class=PlainTextResponse)  # return plain text
def processImage(inputFile: UploadFile = File(...)):

    fileName = inputFile.filename  # test_00.jpg
    fileNameNoExt = os.path.splitext(fileName)[0]  # now test_00

    # put into s3
    try:
        s3.upload_fileobj(inputFile.file, S3_NAME, fileName)

        # actual face recognition step
        # instead of DB, now we send to sqs req q

        sqsReqResult = sqsReq.send_message(
            QueueUrl=sqsReqURL["QueueUrl"],
            MessageBody=fileName,  # only file name, app tier gets file from s3
        )

        #print(json.dumps(sqsReqResult, indent=2))
        
        while True:
            response = sqsRes.receive_message(
                QueueUrl=sqsResURL["QueueUrl"],
                MaxNumberOfMessages=1,
                WaitTimeSeconds=20,
                VisibilityTimeout=10,
            )
            # print(json.dumps(response, indent=2))
            
            if "Messages" in response:
                #there is 1 message
                for incomingResponse in response["Messages"]:
                    msgBody = incomingResponse["Body"] #get string message body
                    if fileNameNoExt in msgBody: #check if this is the message we want
                        #delete msg now
                        sqsRes.delete_message(
                        QueueUrl=sqsResURL["QueueUrl"],
                        ReceiptHandle=incomingResponse["ReceiptHandle"],
                        )
                        return msgBody
                    else: #had to add to try latency fix, was letting them timeout before
                        sqsRes.change_message_visibility(
                        QueueUrl=sqsResURL["QueueUrl"],
                        ReceiptHandle=incomingResponse["ReceiptHandle"],
                        VisibilityTimeout=0
                        )                    
        # print(f"sqsReqURL: {sqsReqURL['QueueUrl']}")
        # print(f"sqsResURL: {sqsResURL['QueueUrl']}")

    except Exception as e:
        print(f"Error uploading file to S3: {e}")
        traceback.print_exc()
        return f"Error uploading file to S3: {str(e)}"


if __name__ == "__main__":
    uvicorn.run("server:app", host="0.0.0.0", port=8000, log_level="info")
