#!/usr/bin/env bash
# Creates the collatz-golf box (ca-central-1), its Elastic IP and security group. Run from whale.
# Then: deploy/dns.sh <ip> and deploy/sync.sh + deploy/bootstrap.sh on the box.
set -euo pipefail
HERE="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
export AWS_DEFAULT_REGION="${REGION:-ca-central-1}"
TYPE="${TYPE:-m7i-flex.large}"
DISK_GB="${DISK_GB:-60}"
NAME=collatz-golf

AMI="$(aws ec2 describe-images --owners 136693071363 \
    --filters 'Name=name,Values=debian-13-amd64-*' Name=architecture,Values=x86_64 Name=state,Values=available \
    --query 'reverse(sort_by(Images,&CreationDate))[0].ImageId' --output text)"
VPC="$(aws ec2 describe-vpcs --filters Name=isDefault,Values=true --query 'Vpcs[0].VpcId' --output text)"
SG="$(aws ec2 describe-security-groups --filters "Name=vpc-id,Values=$VPC" Name=group-name,Values=$NAME \
    --query 'SecurityGroups[0].GroupId' --output text)"
if [[ "$SG" == None ]]; then
    SG="$(aws ec2 create-security-group --group-name $NAME --description 'collatz-golf: ssh and https' --vpc-id "$VPC" \
        --tag-specifications "ResourceType=security-group,Tags=[{Key=Name,Value=$NAME}]" --query GroupId --output text)"
    for port in 22 80 443; do
        aws ec2 authorize-security-group-ingress --group-id "$SG" --protocol tcp --port $port --cidr 0.0.0.0/0 >/dev/null
    done
fi
INSTANCE="$(aws ec2 run-instances --image-id "$AMI" --instance-type "$TYPE" --security-group-ids "$SG" \
    --user-data "file://$HERE/user-data.yaml" --instance-initiated-shutdown-behavior stop \
    --metadata-options HttpTokens=required,HttpPutResponseHopLimit=1,HttpEndpoint=enabled \
    --block-device-mappings "DeviceName=/dev/xvda,Ebs={VolumeSize=$DISK_GB,VolumeType=gp3,Encrypted=true,DeleteOnTermination=true}" \
    --tag-specifications "ResourceType=instance,Tags=[{Key=Name,Value=$NAME},{Key=purpose,Value=collatz-golf}]" \
        "ResourceType=volume,Tags=[{Key=Name,Value=$NAME-root}]" \
    --query 'Instances[0].InstanceId' --output text)"
aws ec2 wait instance-running --instance-ids "$INSTANCE"
ALLOC="$(aws ec2 describe-addresses --filters Name=tag:Name,Values=$NAME --query 'Addresses[0].AllocationId' --output text)"
if [[ "$ALLOC" == None ]]; then
    ALLOC="$(aws ec2 allocate-address --domain vpc \
        --tag-specifications "ResourceType=elastic-ip,Tags=[{Key=Name,Value=$NAME}]" --query AllocationId --output text)"
fi
aws ec2 associate-address --instance-id "$INSTANCE" --allocation-id "$ALLOC" >/dev/null
IP="$(aws ec2 describe-addresses --allocation-ids "$ALLOC" --query 'Addresses[0].PublicIp' --output text)"
# After bootstrap: touch /etc/cloud/cloud-init.disabled on the box, then
#   aws ec2 modify-instance-metadata-options --instance-id $INSTANCE --http-endpoint disabled
echo "instance=$INSTANCE ip=$IP ami=$AMI sg=$SG type=$TYPE"
