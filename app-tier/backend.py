import boto3  # for aws services
import os
from face_recognition import face_match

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

def processMessages ():
    while True: 
        try:
            #1. same logic as server.py, but now retrieve from request Q (first Q)
            incomingMsg = sqsReq.receive_message(
                QueueUrl=sqsReqURL["QueueUrl"],
                MaxNumberOfMessages=1,
                WaitTimeSeconds=20,
            )
            
            if "Messages" in incomingMsg: #msg found, get all details
                entireMessage = incomingMsg["Messages"][0] #only 1 message, so get first one
                fileName = entireMessage["Body"] #incoming body is like "test_000.jpg"
                fileNameNoExt = os.path.splitext(fileName)[0] #now test_00
                receiptHandle = entireMessage["ReceiptHandle"] #get receipt handle to delete later
                
                #6. - identify if DB already has cached result
                dbResult = imageExistsInDB(fileNameNoExt)
                if dbResult is not None: #found in DB, so send back cached result to response Q (second Q)
                    sqsRes.send_message(
                        QueueUrl=sqsResURL["QueueUrl"],
                        MessageBody=fileNameNoExt + ":" + dbResult, #send back result in format "test_000:Paul"
                    )
                else: #not found in DB
                    #2. Fetch the corresponding image from the S3 input bucket.
                    #LOCAL_FILE_PATH = '/tmp/'
                    LOCAL_FILE_PATH = '/tmp/' + fileName #boto3 is very literal so need filename here, not a directory
                    try: 
                        s3.download_file(S3_NAME, fileName, LOCAL_FILE_PATH)
                        
                        #3. Perform model inference for face recognition. 
                        matchResult = face_match(LOCAL_FILE_PATH, 'data.pt')
                        resultName = matchResult[0] #would be "Paul"
                        
                        #4. Store the recognition result in a DynamoDB table. 
                        data={
                                'filename': fileNameNoExt,
                                'result': resultName
                            }
                        table.put_item(Item=data)
                        
                        #5. Push the recognition result to the response queue.
                        sqsRes.send_message(
                            QueueUrl=sqsResURL["QueueUrl"],
                            MessageBody=fileNameNoExt + ":" + resultName, #send back result in format "test_000:Paul"
                        )
                    except Exception as e:
                        print(f"Error: {e}") #no traceback dont want ti import
                        
                #have to delete message from request Q no matter what since it was handled
                sqsReq.delete_message(
                    QueueUrl=sqsReqURL["QueueUrl"],
                    ReceiptHandle=receiptHandle,
                )
        except Exception as e:
            print(f"Error: {e}") #no traceback dont want ti import
                        

def imageExistsInDB(fileNameNoExt):
    try:
        response = table.get_item(Key={"filename": fileNameNoExt})
        if "Item" in response: #if found, just return the name, otherwise return None 
            return response["Item"]["result"] 
    except Exception as e:
        return None
    

if __name__ == "__main__":
    processMessages()