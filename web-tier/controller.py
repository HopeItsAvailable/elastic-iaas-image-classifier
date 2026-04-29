import boto3  # for aws services
import os
import time

AMI_ID = "ami-045334a816a9dc282"
sqsReq = boto3.client("sqs", region_name="us-west-2")
sqsReqURL = sqsReq.get_queue_url(QueueName="1223683773-req-queue")
ec2Client = boto3.client('ec2', region_name='us-west-2')

MAX_APP_INSTANCES = 15

def getQueueLength():
    # #response syntax: {
    #    "Attributes": { 
    #       "string" : "string" 
    #    }
    # }
    attributes = sqsReq.get_queue_attributes(
        QueueUrl=sqsReqURL["QueueUrl"],
        AttributeNames=['ApproximateNumberOfMessages']
    )
    return int(attributes['Attributes']['ApproximateNumberOfMessages'])

def getInstanceInfo():
    response = ec2Client.describe_instances()
    runningInstances = []
    stoppedInstances = [] 
    
    for reservation in response['Reservations']:
        for instance in reservation['Instances']:
            if instance['ImageId'] == AMI_ID: #then it is our app-tier since they all come from the same AMI
                state = instance['State']['Name'] #'Name': 'pending'|'running'|'shutting-down'|'terminated'|'stopping'|'stopped'
                instanceId = instance['InstanceId'] #to delete when scaling down
                if state in ['pending', 'running']: #had to add pending bc latency was too high
                    runningInstances.append((instanceId))
                elif state in ['stopped', 'stopping']:
                    stoppedInstances.append((instanceId))
                    
    return runningInstances, stoppedInstances
def manageInstances():
    while True:
        try:
            msgCount = getQueueLength()
            runningInstances, stoppedInstances = getInstanceInfo()
            runningInstancesCount = len(runningInstances)
            stoppedInstancesCount = len(stoppedInstances)
            
            if msgCount == 0 and runningInstancesCount > 0: #stop all, aka scaling down
                ec2Client.stop_instances(InstanceIds=runningInstances)
            elif msgCount > 0:
                #eg we have 10 messages in q and 2 running instances, we need 8 more (formula is numMsgs - numRunningInstances)
                instancesNeeded = min(msgCount, MAX_APP_INSTANCES) #eg if we have 20 messages but max is 15, we only need 15 total instances
                toStart = instancesNeeded - runningInstancesCount
                
                if toStart > 0 and stoppedInstancesCount > 0: #check if there is even any more to start
                    #start instances - eg if we have 10 stopped and need 3, we need to start (0-3)
                    # Then if we have 7 stopped and need 7, we need to start (0-7)
                    instancesToStart = stoppedInstances[0:min(toStart, stoppedInstancesCount)] #get the first n withouth exceeding what we have left
                    ec2Client.start_instances(InstanceIds=instancesToStart)
        except Exception as e:
            print(f"Error: {e}")        
            
        time.sleep(1)
                    
if __name__ == "__main__":
    manageInstances()