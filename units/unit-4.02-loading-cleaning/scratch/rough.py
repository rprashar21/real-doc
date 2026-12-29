list =["hello"," my "]

sum =0
for text in list:
    sum += len(text.strip()) # strip removes spaces from front as well as back

print(sum)
# now this is a list
#get string

str ="\n".join([item.strip() for item in list]) # strip removes spaces from front as well as back
print(str)
